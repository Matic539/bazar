"""
Pruebas funcionales de registro de ventas.
HU2 - Registrar venta (clase Venta, totales, INSERT transaccional).
HU3 - Buscar productos por SKU / nombre.

Como correr:
    python -m tests.test_ventas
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
from src.menus import productos as prod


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

PREFIJO_TEST = "TST-"
FECHA_TEST = date(2099, 12, 31)  # fecha lejana para no chocar con jornadas reales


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
    """Crea (o reutiliza) una jornada ABIERTA de prueba en FECHA_TEST."""
    fila = query_one("SELECT id FROM jornadas WHERE fecha = %s", (FECHA_TEST,))
    if fila:
        return fila["id"]
    jefe = query_one("SELECT id FROM usuarios WHERE username = 'jefe'")
    return execute(
        "INSERT INTO jornadas (fecha, estado, supervisor_id) VALUES (%s, 'ABIERTO', %s)",
        (FECHA_TEST, jefe["id"]),
    )


def _limpiar() -> None:
    """Borra ventas/jornada/productos de prueba (orden por FKs)."""
    fila = query_one("SELECT id FROM jornadas WHERE fecha = %s", (FECHA_TEST,))
    if fila:
        ventas = query_one("SELECT GROUP_CONCAT(id) AS ids FROM ventas WHERE jornada_id = %s", (fila["id"],))
        # detalle_venta se borra en cascada al borrar la venta (ON DELETE CASCADE)
        execute("DELETE FROM ventas WHERE jornada_id = %s", (fila["id"],))
        execute("DELETE FROM jornadas WHERE id = %s", (fila["id"],))
    execute("DELETE FROM detalle_venta WHERE producto_id IN (SELECT id FROM productos WHERE sku LIKE %s)", (PREFIJO_TEST + "%",))
    execute("DELETE FROM productos WHERE sku LIKE %s", (PREFIJO_TEST + "%",))


# ---------- pruebas ----------

def test_calculo_totales():
    """neto = suma subtotales, iva = 19% del neto, total = neto + iva."""
    v = rv.Venta(vendedor_id=1, jornada_id=1)
    v.agregar_detalle({"id": 1, "sku": "A", "nombre": "Uno", "precio": 1000}, 2)   # 2000
    v.agregar_detalle({"id": 2, "sku": "B", "nombre": "Dos", "precio": 500}, 3)    # 1500
    t = v.calcular_totales()
    _check(t["neto"] == Decimal("3500.00"), f"neto debe ser 3500, fue {t['neto']}")
    _check(t["iva"] == Decimal("665.00"), f"iva debe ser 665, fue {t['iva']}")
    _check(t["total"] == Decimal("4165.00"), f"total debe ser 4165, fue {t['total']}")


def test_agregar_mismo_producto_suma_cantidad():
    """Agregar dos veces el mismo producto suma la cantidad, no duplica la linea."""
    v = rv.Venta(vendedor_id=1, jornada_id=1)
    p = {"id": 7, "sku": "X", "nombre": "Equis", "precio": 100}
    v.agregar_detalle(p, 1)
    v.agregar_detalle(p, 4)
    _check(len(v.detalles) == 1, "debe haber una sola linea")
    _check(v.detalles[0].cantidad == 5, "la cantidad debe sumarse a 5")


def test_buscar_por_sku_y_nombre():
    """HU3: busca por SKU exacto y por nombre parcial; ignora inactivos."""
    prod.agregar_producto(PREFIJO_TEST + "BUS1", "Cuaderno Test", 1200)
    prod.agregar_producto(PREFIJO_TEST + "BUS2", "Cuaderno Grande Test", 2200)
    pid_off = prod.agregar_producto(PREFIJO_TEST + "OFF", "Inactivo Test", 999)
    prod.cambiar_estado_producto(pid_off, False)

    por_sku = rv.buscar_productos(PREFIJO_TEST + "BUS1")
    _check(len(por_sku) == 1 and por_sku[0]["sku"] == PREFIJO_TEST + "BUS1",
           "la busqueda por SKU exacto debe traer 1 producto")

    por_nombre = rv.buscar_productos("Cuaderno Test")
    _check(any(p["sku"] == PREFIJO_TEST + "BUS1" for p in por_nombre),
           "la busqueda por nombre debe encontrar el cuaderno")

    inactivos = rv.buscar_productos("Inactivo Test")
    _check(len(inactivos) == 0, "los productos inactivos no deben aparecer en la busqueda")


def test_guardar_venta_persiste_cabecera_y_detalle():
    """HU2: guardar_venta inserta la cabecera y el detalle de forma consistente."""
    jornada_id = _jornada_test_id()
    vendedor = _vendedor()
    pid1 = prod.agregar_producto(PREFIJO_TEST + "V1", "Venta Item 1", 1000)
    pid2 = prod.agregar_producto(PREFIJO_TEST + "V2", "Venta Item 2", 2500)

    venta = rv.Venta(vendedor.id, jornada_id)
    venta.agregar_detalle({"id": pid1, "sku": PREFIJO_TEST + "V1", "nombre": "Venta Item 1", "precio": 1000}, 2)
    venta.agregar_detalle({"id": pid2, "sku": PREFIJO_TEST + "V2", "nombre": "Venta Item 2", "precio": 2500}, 1)

    res = rv.guardar_venta(venta)
    _check(res["venta_id"] > 0, "debe devolver el id de la venta")
    _check(res["neto"] == Decimal("4500.00"), f"neto esperado 4500, fue {res['neto']}")

    cab = query_one("SELECT total_neto, iva, total FROM ventas WHERE id = %s", (res["venta_id"],))
    _check(cab is not None, "la cabecera de la venta debe existir en la BD")
    _check(Decimal(cab["total"]) == Decimal("5355.00"), f"total en BD esperado 5355, fue {cab['total']}")

    n = query_one("SELECT COUNT(*) AS n FROM detalle_venta WHERE venta_id = %s", (res["venta_id"],))
    _check(n["n"] == 2, f"deben existir 2 lineas de detalle, hay {n['n']}")


def test_no_guardar_venta_vacia():
    """No se debe poder guardar una venta sin productos."""
    venta = rv.Venta(vendedor_id=1, jornada_id=_jornada_test_id())
    try:
        rv.guardar_venta(venta)
        raise AssertionError("debio lanzar ValueError por venta vacia")
    except ValueError:
        pass


PRUEBAS = [
    ("calculo de neto/IVA/total",                test_calculo_totales),
    ("agregar mismo producto suma cantidad",     test_agregar_mismo_producto_suma_cantidad),
    ("HU3 buscar por SKU y nombre",              test_buscar_por_sku_y_nombre),
    ("HU2 guardar venta persiste cab+detalle",   test_guardar_venta_persiste_cabecera_y_detalle),
    ("no guardar venta vacia",                   test_no_guardar_venta_vacia),
]


def main() -> int:
    print("=" * 60)
    print("  Pruebas funcionales - HU2/HU3 registro de ventas")
    print("=" * 60)

    if not test_connection():
        print("\n  No hay conexion con la BD. Aborto.")
        print("  Verifica .env y que MySQL este corriendo.")
        return 1

    rv.pausar = lambda *a, **k: None
    prod.pausar = lambda *a, **k: None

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
