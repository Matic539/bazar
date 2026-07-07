"""
Pruebas del modulo de informes.
HU10.5 - Pruebas del informe con datos de varios dias en la BD. (Mario Aguirre)
HU11.4 - Validar seleccion y pruebas con varios vendedores. (Matias Lopez)

Como correr:
    python -m tests.test_informes
"""
from __future__ import annotations

import sys
import traceback
from datetime import date
from decimal import Decimal
from typing import Callable

from src.auth import Usuario, ROL_VENDEDOR
from src.db import execute, query_one, test_connection
from src.menus import informes as inf
from src.menus import registrar_venta as rv
from src.menus.documentos import guardar_cliente


# ---------- mini framework de aserciones, sin dependencias externas ----------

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

PREFIJO_TEST = "TSTI-"
FECHA_TEST_1 = date(2098, 12, 30)   # dos dias lejanos para no chocar con
FECHA_TEST_2 = date(2098, 12, 31)   # jornadas reales ni con otras pruebas
RUT_CLIENTE_TEST = "99.999.999-I"

_estado = {}  # ids creados por _preparar_datos()


def _vendedor(username: str) -> Usuario:
    fila = query_one(
        "SELECT id, nombre_completo, username, rol_id FROM usuarios WHERE username = %s",
        (username,),
    )
    _check(fila is not None, f"no existe el usuario '{username}' (corre el seed)")
    return Usuario(
        id=fila["id"], nombre_completo=fila["nombre_completo"],
        username=fila["username"], rol=ROL_VENDEDOR, rol_id=fila["rol_id"],
    )


def _limpiar() -> None:
    """Borra todo lo creado por estas pruebas (orden por FKs)."""
    for fecha in (FECHA_TEST_1, FECHA_TEST_2):
        fila = query_one("SELECT id FROM jornadas WHERE fecha = %s", (fecha,))
        if fila:
            execute("DELETE FROM ventas WHERE jornada_id = %s", (fila["id"],))
            execute("DELETE FROM auditoria_jornadas WHERE jornada_id = %s", (fila["id"],))
            execute("DELETE FROM jornadas WHERE id = %s", (fila["id"],))
    execute("DELETE FROM productos WHERE sku LIKE %s", (PREFIJO_TEST + "%",))
    execute("DELETE FROM clientes WHERE rut = %s", (RUT_CLIENTE_TEST,))
    execute("DELETE FROM usuarios WHERE username = %s", ("vende2_tst",))


def _preparar_datos() -> None:
    """
    Escenario con datos de varios dias (HU10.5) y varios vendedores (HU11.4):

      Dia 1 (FECHA_TEST_1):
        - vende  : BOLETA  por neto 2000 / iva 380 / total 2380
        - vende2 : FACTURA por neto 3000 / iva 570 / total 3570 (con cliente)
      Dia 2 (FECHA_TEST_2):
        - vende  : BOLETA  por neto 1000 / iva 190 / total 1190
    """
    _limpiar()

    jefe = query_one("SELECT id FROM usuarios WHERE username = 'jefe'")
    vende = _vendedor("vende")

    # Segundo vendedor exclusivo de estas pruebas.
    execute(
        """
        INSERT INTO usuarios (nombre_completo, username, password, rol_id, estado)
        VALUES ('Vendedor Dos Test', 'vende2_tst', 'x', %s, TRUE)
        """,
        (vende.rol_id,),
    )
    vende2 = _vendedor("vende2_tst")

    j1 = execute(
        "INSERT INTO jornadas (fecha, estado, supervisor_id) VALUES (%s, 'CERRADO', %s)",
        (FECHA_TEST_1, jefe["id"]),
    )
    j2 = execute(
        "INSERT INTO jornadas (fecha, estado, supervisor_id) VALUES (%s, 'ABIERTO', %s)",
        (FECHA_TEST_2, jefe["id"]),
    )

    pid = execute(
        "INSERT INTO productos (sku, nombre, precio) VALUES (%s, %s, %s)",
        (PREFIJO_TEST + "P1", "Producto Informes Test", 1000),
    )
    prod = {"id": pid, "sku": PREFIJO_TEST + "P1",
            "nombre": "Producto Informes Test", "precio": 1000}

    # Dia 1: boleta de 'vende' (2 x 1000)
    v = rv.Venta(vende.id, j1)
    v.agregar_detalle(prod, 2)
    rv.guardar_venta(v, "BOLETA")

    # Dia 1: factura de 'vende2' (3 x 1000) con cliente
    cliente_id = guardar_cliente({
        "razon_social": "Cliente Informes SpA",
        "rut": RUT_CLIENTE_TEST,
        "giro": "Pruebas",
        "direccion": "Calle Falsa 123",
    })
    v = rv.Venta(vende2.id, j1)
    v.agregar_detalle(prod, 3)
    rv.guardar_venta(v, "FACTURA", cliente_id)

    # Dia 2: boleta de 'vende' (1 x 1000)
    v = rv.Venta(vende.id, j2)
    v.agregar_detalle(prod, 1)
    rv.guardar_venta(v, "BOLETA")

    _estado.update({"j1": j1, "j2": j2, "vende": vende, "vende2": vende2})


# -------------------------- pruebas HU10 --------------------------

def test_resumen_del_dia():
    """El resumen del dia 1 debe sumar ambas ventas (neto 5000 / iva 950 / total 5950)."""
    datos = inf.informe_diario(_estado["j1"])
    r = datos["resumen"]
    _check(int(r["n_ventas"]) == 2, f"deben ser 2 ventas, fueron {r['n_ventas']}")
    _check(Decimal(r["neto"]) == Decimal("5000.00"), f"neto debe ser 5000, fue {r['neto']}")
    _check(Decimal(r["iva"]) == Decimal("950.00"), f"iva debe ser 950, fue {r['iva']}")
    _check(Decimal(r["total"]) == Decimal("5950.00"), f"total debe ser 5950, fue {r['total']}")


def test_totales_por_tipo_documento():
    """Debe haber una fila BOLETA (2380) y una FACTURA (3570) con neto/iva/total."""
    datos = inf.informe_diario(_estado["j1"])
    por_doc = {d["documento"]: d for d in datos["por_documento"]}
    _check(set(por_doc) == {"BOLETA", "FACTURA"},
           f"deben aparecer BOLETA y FACTURA, vinieron {set(por_doc)}")
    _check(Decimal(por_doc["BOLETA"]["total"]) == Decimal("2380.00"),
           f"total boletas debe ser 2380, fue {por_doc['BOLETA']['total']}")
    _check(Decimal(por_doc["FACTURA"]["total"]) == Decimal("3570.00"),
           f"total facturas debe ser 3570, fue {por_doc['FACTURA']['total']}")
    _check(Decimal(por_doc["FACTURA"]["neto"]) == Decimal("3000.00"),
           "la fila FACTURA debe traer el neto desglosado")
    _check(Decimal(por_doc["FACTURA"]["iva"]) == Decimal("570.00"),
           "la fila FACTURA debe traer el IVA desglosado")


def test_detalle_de_facturas():
    """El informe debe traer el detalle de la factura con cliente y vendedor."""
    datos = inf.informe_diario(_estado["j1"])
    _check(len(datos["facturas"]) == 1, f"debe haber 1 factura, hubo {len(datos['facturas'])}")
    f = datos["facturas"][0]
    _check(f["cliente"] == "Cliente Informes SpA", f"cliente equivocado: {f['cliente']}")
    _check(f["vendedor"] == "Vendedor Dos Test", f"vendedor equivocado: {f['vendedor']}")
    _check(Decimal(f["total"]) == Decimal("3570.00"), f"total factura: {f['total']}")


def test_vendedor_del_dia():
    """El ranking por vendedor debe dejar primero a 'vende2' (3570 > 2380)."""
    datos = inf.informe_diario(_estado["j1"])
    _check(len(datos["por_vendedor"]) == 2, "deben aparecer los 2 vendedores del dia")
    top = datos["por_vendedor"][0]
    _check(top["vendedor"] == "Vendedor Dos Test",
           f"el vendedor del dia debe ser 'Vendedor Dos Test', fue {top['vendedor']}")


def test_dia_sin_ventas_da_cero():
    """Una jornada sin ventas debe dar resumen en cero y listas vacias."""
    jefe = query_one("SELECT id FROM usuarios WHERE username = 'jefe'")
    j_vacia = execute(
        "INSERT INTO jornadas (fecha, estado, supervisor_id) VALUES ('2098-12-29', 'CERRADO', %s)",
        (jefe["id"],),
    )
    try:
        datos = inf.informe_diario(j_vacia)
        _check(int(datos["resumen"]["n_ventas"]) == 0, "n_ventas debe ser 0")
        _check(Decimal(datos["resumen"]["total"]) == 0, "total debe ser 0")
        _check(datos["por_documento"] == [], "por_documento debe venir vacio")
        _check(datos["facturas"] == [], "facturas debe venir vacio")
    finally:
        execute("DELETE FROM jornadas WHERE id = %s", (j_vacia,))


def test_listar_jornadas_incluye_totales():
    """listar_jornadas debe traer las jornadas de prueba con n_ventas y total."""
    jornadas = {str(j["fecha"]): j for j in inf.listar_jornadas(limite=100)}
    _check(str(FECHA_TEST_1) in jornadas, "falta la jornada del dia 1")
    j1 = jornadas[str(FECHA_TEST_1)]
    _check(int(j1["n_ventas"]) == 2 and Decimal(j1["total"]) == Decimal("5950.00"),
           f"dia 1 debe listar 2 ventas y total 5950, vino {j1}")


# -------------------------- pruebas HU11 --------------------------

def test_listar_vendedores_con_ventas():
    """Ambos vendedores de prueba deben aparecer con su conteo de ventas."""
    vendedores = {v["username"]: v for v in inf.listar_vendedores_con_ventas()}
    _check("vende" in vendedores, "'vende' debe aparecer (tiene ventas)")
    _check("vende2_tst" in vendedores, "'vende2_tst' debe aparecer (tiene ventas)")
    _check(int(vendedores["vende2_tst"]["n_ventas"]) == 1,
           "'vende2_tst' debe registrar exactamente 1 venta")


def test_dias_con_ventas_filtra_por_vendedor():
    """HU11: 'vende' tiene 2 dias con ventas; 'vende2' solo 1 (el dia 1)."""
    dias_v1 = inf.dias_con_ventas_de(_estado["vende"].id)
    fechas_v1 = {str(d["fecha"]) for d in dias_v1}
    _check({str(FECHA_TEST_1), str(FECHA_TEST_2)} <= fechas_v1,
           f"'vende' debe tener ambos dias de prueba, vino {fechas_v1}")

    dias_v2 = inf.dias_con_ventas_de(_estado["vende2"].id)
    fechas_v2 = {str(d["fecha"]) for d in dias_v2}
    _check(fechas_v2 == {str(FECHA_TEST_1)},
           f"'vende2_tst' solo debe tener el dia 1, vino {fechas_v2}")


def test_agregados_por_dia_del_vendedor():
    """Los agregados del dia 1 de 'vende' deben ser neto 2000 / iva 380 / total 2380."""
    dias = {str(d["fecha"]): d for d in inf.dias_con_ventas_de(_estado["vende"].id)}
    d1 = dias[str(FECHA_TEST_1)]
    _check(Decimal(d1["neto"]) == Decimal("2000.00"), f"neto: {d1['neto']}")
    _check(Decimal(d1["iva"]) == Decimal("380.00"), f"iva: {d1['iva']}")
    _check(Decimal(d1["total"]) == Decimal("2380.00"), f"total: {d1['total']}")


def test_menu_informes_rechaza_a_no_jefes():
    """El submenu de informes debe rechazar a un vendedor."""
    inf.pausar = lambda *a, **k: None  # silenciar la pausa interactiva
    try:
        inf.menu_informes(_estado["vende"])  # debe retornar sin pedir input
    except Exception as e:
        raise AssertionError(f"no debe lanzar excepcion, lanzo {type(e).__name__}: {e}")


# ---------------------- runner ----------------------

PRUEBAS = [
    ("HU10 resumen del dia (neto/iva/total)",     test_resumen_del_dia),
    ("HU10 totales por tipo de documento",        test_totales_por_tipo_documento),
    ("HU10 detalle por factura con cliente",      test_detalle_de_facturas),
    ("HU10 identifica al vendedor del dia",       test_vendedor_del_dia),
    ("HU10 dia sin ventas da cero",               test_dia_sin_ventas_da_cero),
    ("HU10 listar_jornadas trae totales",         test_listar_jornadas_incluye_totales),
    ("HU11 lista vendedores con ventas",          test_listar_vendedores_con_ventas),
    ("HU11 solo dias con ventas del vendedor",    test_dias_con_ventas_filtra_por_vendedor),
    ("HU11 agregados por dia del vendedor",       test_agregados_por_dia_del_vendedor),
    ("HU10/11 informes restringidos al jefe",     test_menu_informes_rechaza_a_no_jefes),
]


def main() -> int:
    print("=" * 60)
    print("  Pruebas - HU10 informe diario / HU11 filtro por vendedor")
    print("=" * 60)

    if not test_connection():
        print("\n  No hay conexion con la BD. Aborto.")
        print("  Verifica .env y que MySQL este corriendo.")
        return 1

    ok = 0
    try:
        _preparar_datos()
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
