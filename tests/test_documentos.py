"""
Pruebas funcionales de documentos tributarios.
HU4 - Generar boleta (Mario Aguirre).
HU5 - Generar factura con datos del cliente (Isaias Baeza).

Como correr:
    python -m tests.test_documentos
"""
from __future__ import annotations

import sys
import traceback
from datetime import date
from decimal import Decimal
from typing import Callable

from src.auth import Usuario, ROL_VENDEDOR
from src.db import execute, query_one, test_connection
from src.menus import registrar_venta as rv
from src.menus import documentos as doc


# ---------- mini framework ----------

def _check(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def _run(nombre: str, fn: Callable[[], None]) -> bool:
    try:
        fn()
        print(f"  [OK]   {nombre}")
        return True
    except AssertionError as e:
        print(f"  [FAIL] {nombre}: {e}")
        return False
    except Exception as e:
        print(f"  [ERR]  {nombre}: {type(e).__name__}: {e}")
        traceback.print_exc()
        return False


# ---------- utilidades ----------

PREFIJO_TEST = "TSTD-"
RUT_TEST = "99.999.999-9"
FECHA_TEST = date(2099, 12, 30)  # fecha lejana para no chocar con jornadas reales


def _vendedor() -> Usuario:
    fila = query_one(
        "SELECT id, nombre_completo, username, rol_id FROM usuarios WHERE username = %s",
        ("vende",),
    )
    _check(fila is not None, "no existe el usuario 'vende' (corre el seed)")
    return Usuario(
        id=fila["id"], nombre_completo=fila["nombre_completo"],
        username=fila["username"], rol=ROL_VENDEDOR, rol_id=fila["rol_id"],
    )


def _jornada_test_id() -> int:
    fila = query_one("SELECT id FROM jornadas WHERE fecha = %s", (FECHA_TEST,))
    if fila:
        return fila["id"]
    jefe = query_one("SELECT id FROM usuarios WHERE username = 'jefe'")
    return execute(
        "INSERT INTO jornadas (fecha, estado, supervisor_id) VALUES (%s, 'ABIERTO', %s)",
        (FECHA_TEST, jefe["id"]),
    )


def _producto_test() -> dict:
    """Crea (o reutiliza) un producto de prueba a $1.000."""
    sku = PREFIJO_TEST + "P1"
    fila = query_one("SELECT id FROM productos WHERE sku = %s", (sku,))
    pid = fila["id"] if fila else execute(
        "INSERT INTO productos (sku, nombre, precio) VALUES (%s, %s, %s)",
        (sku, "Producto Documento Test", 1000),
    )
    return {"id": pid, "sku": sku, "nombre": "Producto Documento Test", "precio": 1000}


def _carrito_de_prueba() -> rv.Venta:
    """Carrito con 2 unidades a $1.000 -> neto 2000, iva 380, total 2380."""
    vend = _vendedor()
    jid = _jornada_test_id()
    p = _producto_test()
    venta = rv.Venta(vend.id, jid)
    venta.agregar_detalle(p, 2)
    return venta


def _limpiar() -> None:
    """Borra ventas/jornada/cliente/productos de prueba (orden por FKs)."""
    fila = query_one("SELECT id FROM jornadas WHERE fecha = %s", (FECHA_TEST,))
    if fila:
        # detalle_venta se borra en cascada al borrar la venta (ON DELETE CASCADE)
        execute("DELETE FROM ventas WHERE jornada_id = %s", (fila["id"],))
        execute("DELETE FROM jornadas WHERE id = %s", (fila["id"],))
    execute("DELETE FROM clientes WHERE rut = %s", (RUT_TEST,))
    execute(
        "DELETE FROM detalle_venta WHERE producto_id IN "
        "(SELECT id FROM productos WHERE sku LIKE %s)",
        (PREFIJO_TEST + "%",),
    )
    execute("DELETE FROM productos WHERE sku LIKE %s", (PREFIJO_TEST + "%",))


def _cliente_test() -> dict:
    return {
        "razon_social": "Cliente Documento Test SpA",
        "rut": RUT_TEST,
        "giro": "Giro de prueba",
        "direccion": "Calle Falsa 123",
    }


# ---------- pruebas HU4 (boleta) ----------

def test_generar_boleta_persiste_y_folio():
    """HU4: generar_boleta guarda la venta como BOLETA, sin cliente, con folio."""
    carrito = _carrito_de_prueba()
    res = doc.generar_boleta(carrito)

    _check(res["venta_id"] > 0, "debe devolver el id de la venta")
    _check(res["folio"].startswith("BOL-"), f"folio de boleta invalido: {res['folio']}")
    _check(Decimal(res["total"]) == Decimal("2380.00"), f"total esperado 2380, fue {res['total']}")

    fila = query_one(
        """
        SELECT td.nombre AS doc, v.cliente_id
        FROM ventas v JOIN tipos_documento td ON td.id = v.tipo_documento_id
        WHERE v.id = %s
        """,
        (res["venta_id"],),
    )
    _check(fila["doc"] == "BOLETA", f"el documento debe ser BOLETA, fue {fila['doc']}")
    _check(fila["cliente_id"] is None, "la boleta no debe tener cliente asociado")


def test_boleta_texto_contiene_totales():
    """HU4.3: la vista previa de la boleta incluye titulo y totales."""
    carrito = _carrito_de_prueba()
    res = doc.generar_boleta(carrito)
    texto = res["texto"]
    _check("BOLETA" in texto, "la boleta debe titularse BOLETA")
    _check(res["folio"] in texto, "la boleta debe mostrar su folio")
    _check("$2,380" in texto, "la boleta debe mostrar el total $2,380")


# ---------- pruebas HU5 (factura) ----------

def test_guardar_cliente_inserta_y_reutiliza():
    """HU5: guardar_cliente inserta y reutiliza por RUT (no duplica)."""
    cid1 = doc.guardar_cliente(_cliente_test())
    cid2 = doc.guardar_cliente(_cliente_test())
    _check(cid1 == cid2, "el mismo RUT no debe crear dos clientes")
    n = query_one("SELECT COUNT(*) AS n FROM clientes WHERE rut = %s", (RUT_TEST,))
    _check(n["n"] == 1, f"debe existir 1 cliente con ese RUT, hay {n['n']}")


def test_generar_factura_persiste_con_cliente():
    """HU5: generar_factura guarda la venta como FACTURA con cliente y folio."""
    carrito = _carrito_de_prueba()
    res = doc.generar_factura(carrito, _cliente_test())

    _check(res["folio"].startswith("FAC-"), f"folio de factura invalido: {res['folio']}")
    _check(res["cliente_id"] > 0, "la factura debe tener un cliente asociado")

    fila = query_one(
        """
        SELECT td.nombre AS doc, v.cliente_id
        FROM ventas v JOIN tipos_documento td ON td.id = v.tipo_documento_id
        WHERE v.id = %s
        """,
        (res["venta_id"],),
    )
    _check(fila["doc"] == "FACTURA", f"el documento debe ser FACTURA, fue {fila['doc']}")
    _check(fila["cliente_id"] == res["cliente_id"], "la venta debe enlazar al cliente")


def test_factura_texto_desglosa_neto_iva_total():
    """HU5.4: la factura muestra datos del cliente y desglose neto/IVA/total."""
    carrito = _carrito_de_prueba()
    res = doc.generar_factura(carrito, _cliente_test())
    texto = res["texto"]
    _check("FACTURA" in texto, "la factura debe titularse FACTURA")
    _check(RUT_TEST in texto, "la factura debe mostrar el RUT del cliente")
    _check("Cliente Documento Test SpA" in texto, "la factura debe mostrar la razon social")
    _check("$2,000" in texto, "debe mostrar el neto $2,000")
    _check("IVA 19%" in texto and "$380" in texto, "debe mostrar el IVA 19% ($380)")
    _check("$2,380" in texto, "debe mostrar el total $2,380")


PRUEBAS = [
    ("HU4 generar_boleta persiste + folio",       test_generar_boleta_persiste_y_folio),
    ("HU4 vista previa boleta con totales",        test_boleta_texto_contiene_totales),
    ("HU5 guardar_cliente inserta y reutiliza",    test_guardar_cliente_inserta_y_reutiliza),
    ("HU5 generar_factura persiste con cliente",   test_generar_factura_persiste_con_cliente),
    ("HU5 factura desglosa neto/IVA/total",        test_factura_texto_desglosa_neto_iva_total),
]


def main() -> int:
    print("=" * 60)
    print("  Pruebas funcionales - HU4 boleta / HU5 factura")
    print("=" * 60)

    if not test_connection():
        print("\n  No hay conexion con la BD. Aborto.")
        print("  Verifica .env y que MySQL este corriendo.")
        return 1

    rv.pausar = lambda *a, **k: None

    ok = 0
    try:
        _limpiar()
        for nombre, fn in PRUEBAS:
            if _run(nombre, fn):
                ok += 1
    finally:
        _limpiar()

    total = len(PRUEBAS)
    print("-" * 60)
    print(f"  Resultado: {ok}/{total} pruebas pasaron")
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
