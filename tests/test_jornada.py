"""
Pruebas funcionales del flujo de jornada.
HU8.4 - Pruebas funcionales del flujo de apertura contra la BD.
         Autor: equipo Bazar (tarea de Mario Aguirre).
HU9.4 - Pruebas del flujo apertura -> ventas -> cierre y de la
         consolidacion del dia. Autor: Matias Lopez.
"""
from __future__ import annotations

import sys
import traceback
from datetime import date
from decimal import Decimal
from typing import Callable

from src.auth import Usuario, ROL_JEFE, ROL_VENDEDOR
from src.db import execute, query_one, test_connection
from src.menus import jornada as jornada_mod
from src.menus import registrar_venta as rv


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


# ---------- utilidades de apoyo ----------

def _usuario_de(username: str, rol: str) -> Usuario:
    """Construye un Usuario real tomando el id/datos desde la BD."""
    fila = query_one(
        "SELECT id, nombre_completo, username, rol_id FROM usuarios WHERE username = %s",
        (username,),
    )
    _check(fila is not None, f"no existe el usuario de prueba '{username}' (corre el seed)")
    return Usuario(
        id=fila["id"],
        nombre_completo=fila["nombre_completo"],
        username=fila["username"],
        rol=rol,
        rol_id=fila["rol_id"],
    )


PREFIJO_TEST = "TSTJ-"


def _limpiar_jornada_hoy() -> None:
    """
    Borra la jornada de hoy con todo lo que cuelga de ella y los productos
    de prueba. Orden por FKs: detalle_venta -> ventas -> auditoria -> jornada.
    """
    hoy = date.today()
    fila = query_one("SELECT id FROM jornadas WHERE fecha = %s", (hoy,))
    if fila:
        # detalle_venta se borra en cascada al borrar la venta (ON DELETE CASCADE)
        execute("DELETE FROM ventas WHERE jornada_id = %s", (fila["id"],))
        execute("DELETE FROM auditoria_jornadas WHERE jornada_id = %s", (fila["id"],))
        execute("DELETE FROM jornadas WHERE id = %s", (fila["id"],))
    # Productos de prueba creados por las pruebas de consolidacion.
    execute(
        "DELETE FROM detalle_venta WHERE producto_id IN "
        "(SELECT id FROM productos WHERE sku LIKE %s)",
        (PREFIJO_TEST + "%",),
    )
    execute("DELETE FROM productos WHERE sku LIKE %s", (PREFIJO_TEST + "%",))


def _vendedor() -> Usuario:
    return _usuario_de("vende", ROL_VENDEDOR)


def _crear_venta_para_jornada(jornada_id: int, vendedor: Usuario) -> dict:
    """Crea un producto de prueba y guarda una venta de 2 unidades a $1.000."""
    pid = execute(
        "INSERT INTO productos (sku, nombre, precio) VALUES (%s, %s, %s)",
        (PREFIJO_TEST + "P1", "Producto Consolidacion Test", 1000),
    )
    venta = rv.Venta(vendedor.id, jornada_id)
    venta.agregar_detalle(
        {"id": pid, "sku": PREFIJO_TEST + "P1", "nombre": "Producto Consolidacion Test", "precio": 1000},
        2,
    )
    return rv.guardar_venta(venta)  # neto 2000, iva 380, total 2380


# Silenciar el pausar() interactivo durante las pruebas.
jornada_mod.pausar = lambda *a, **k: None
rv.pausar = lambda *a, **k: None


# -------------------------- pruebas --------------------------

def test_abrir_dia_inserta_jornada_y_auditoria():
    """El jefe abre el dia: debe crearse la jornada ABIERTO y la auditoria APERTURA."""
    _limpiar_jornada_hoy()
    jefe = _usuario_de("jefe", ROL_JEFE)

    jornada_mod.abrir_dia(jefe)

    hoy = date.today()
    jornada = query_one(
        "SELECT id, estado, supervisor_id FROM jornadas WHERE fecha = %s", (hoy,)
    )
    _check(jornada is not None, "deberia existir una jornada para hoy tras abrir_dia()")
    _check(jornada["estado"] == "ABIERTO", f"estado debe ser ABIERTO, vino {jornada['estado']}")
    _check(jornada["supervisor_id"] == jefe.id, "supervisor_id debe ser el jefe que abrio")

    aud = query_one(
        "SELECT accion FROM auditoria_jornadas WHERE jornada_id = %s AND accion = 'APERTURA'",
        (jornada["id"],),
    )
    _check(aud is not None, "deberia existir un registro de auditoria APERTURA")


def test_abrir_dia_no_duplica_si_ya_existe():
    """Abrir dos veces el mismo dia no debe crear una segunda jornada."""
    _limpiar_jornada_hoy()
    jefe = _usuario_de("jefe", ROL_JEFE)

    jornada_mod.abrir_dia(jefe)   # primera apertura
    jornada_mod.abrir_dia(jefe)   # intento de segunda apertura

    hoy = date.today()
    n = query_one("SELECT COUNT(*) AS n FROM jornadas WHERE fecha = %s", (hoy,))
    _check(n["n"] == 1, f"solo debe haber 1 jornada para hoy, hay {n['n']}")


def test_vendedor_no_puede_abrir_dia():
    """Restriccion de rol: un vendedor no debe poder abrir el dia."""
    _limpiar_jornada_hoy()
    vende = _usuario_de("vende", ROL_VENDEDOR)

    jornada_mod.abrir_dia(vende)

    hoy = date.today()
    jornada = query_one("SELECT id FROM jornadas WHERE fecha = %s", (hoy,))
    _check(jornada is None, "un vendedor NO debe crear ninguna jornada")


# -------------------- HU9: cierre y consolidacion --------------------

def test_cerrar_dia_actualiza_estado_y_auditoria():
    """HU9: el jefe cierra el dia -> estado CERRADO + auditoria CIERRE."""
    _limpiar_jornada_hoy()
    jefe = _usuario_de("jefe", ROL_JEFE)

    jornada_mod.abrir_dia(jefe)
    jornada_mod.cerrar_dia(jefe)

    hoy = date.today()
    jornada = query_one("SELECT id, estado, fecha_cierre FROM jornadas WHERE fecha = %s", (hoy,))
    _check(jornada is not None, "deberia existir una jornada para hoy")
    _check(jornada["estado"] == "CERRADO", f"estado debe ser CERRADO, vino {jornada['estado']}")
    _check(jornada["fecha_cierre"] is not None, "fecha_cierre debe quedar registrada al cerrar")

    aud = query_one(
        "SELECT accion FROM auditoria_jornadas WHERE jornada_id = %s AND accion = 'CIERRE'",
        (jornada["id"],),
    )
    _check(aud is not None, "deberia existir un registro de auditoria CIERRE")


def test_no_se_puede_cerrar_dia_inexistente():
    """HU9: cerrar sin una jornada abierta no debe crear ni cerrar nada."""
    _limpiar_jornada_hoy()
    jefe = _usuario_de("jefe", ROL_JEFE)

    jornada_mod.cerrar_dia(jefe)  # no hay jornada hoy

    hoy = date.today()
    jornada = query_one("SELECT id FROM jornadas WHERE fecha = %s", (hoy,))
    _check(jornada is None, "no debe existir ninguna jornada si nunca se abrio")


def test_vendedor_no_puede_cerrar_dia():
    """HU9: restriccion de rol, un vendedor no debe poder cerrar el dia."""
    _limpiar_jornada_hoy()
    jefe = _usuario_de("jefe", ROL_JEFE)
    vende = _usuario_de("vende", ROL_VENDEDOR)

    jornada_mod.abrir_dia(jefe)
    jornada_mod.cerrar_dia(vende)  # intento invalido

    hoy = date.today()
    jornada = query_one("SELECT estado FROM jornadas WHERE fecha = %s", (hoy,))
    _check(jornada["estado"] == "ABIERTO", "el vendedor NO debe poder cerrar la jornada")


def test_consolidar_dia_agrega_ventas():
    """HU9: consolidar_dia suma neto/IVA/total y desglosa por documento/vendedor."""
    _limpiar_jornada_hoy()
    jefe = _usuario_de("jefe", ROL_JEFE)
    vende = _vendedor()

    jornada_mod.abrir_dia(jefe)
    hoy = date.today()
    jornada = query_one("SELECT id FROM jornadas WHERE fecha = %s", (hoy,))

    _crear_venta_para_jornada(jornada["id"], vende)  # neto 2000, iva 380, total 2380

    datos = jornada_mod.consolidar_dia(jornada["id"])
    r = datos["resumen"]
    _check(int(r["n_ventas"]) == 1, f"debe haber 1 venta, hay {r['n_ventas']}")
    _check(Decimal(r["neto"]) == Decimal("2000.00"), f"neto esperado 2000, fue {r['neto']}")
    _check(Decimal(r["iva"]) == Decimal("380.00"), f"iva esperado 380, fue {r['iva']}")
    _check(Decimal(r["total"]) == Decimal("2380.00"), f"total esperado 2380, fue {r['total']}")

    _check(len(datos["por_documento"]) == 1, "debe haber 1 tipo de documento (BOLETA)")
    _check(datos["por_documento"][0]["documento"] == "BOLETA", "el documento debe ser BOLETA")
    _check(len(datos["por_vendedor"]) == 1, "debe haber 1 vendedor en el desglose")


def test_consolidar_dia_sin_ventas_da_cero():
    """HU9: una jornada sin ventas consolida en 0 sin reventar."""
    _limpiar_jornada_hoy()
    jefe = _usuario_de("jefe", ROL_JEFE)

    jornada_mod.abrir_dia(jefe)
    hoy = date.today()
    jornada = query_one("SELECT id FROM jornadas WHERE fecha = %s", (hoy,))

    datos = jornada_mod.consolidar_dia(jornada["id"])
    _check(int(datos["resumen"]["n_ventas"]) == 0, "sin ventas, n_ventas debe ser 0")
    _check(Decimal(datos["resumen"]["total"]) == Decimal("0"), "sin ventas, total debe ser 0")
    _check(datos["por_documento"] == [], "sin ventas no debe haber desglose por documento")


def test_flujo_completo_apertura_ventas_cierre():
    """HU9: flujo end-to-end apertura -> venta -> cierre con consolidacion."""
    _limpiar_jornada_hoy()
    jefe = _usuario_de("jefe", ROL_JEFE)
    vende = _vendedor()

    # 1) apertura
    jornada_mod.abrir_dia(jefe)
    hoy = date.today()
    jornada = query_one("SELECT id, estado FROM jornadas WHERE fecha = %s", (hoy,))
    _check(jornada["estado"] == "ABIERTO", "tras abrir, la jornada debe estar ABIERTO")

    # 2) venta dentro de la jornada abierta
    res = _crear_venta_para_jornada(jornada["id"], vende)
    _check(res["venta_id"] > 0, "la venta debe persistir con id")

    # 3) cierre + consolidacion
    jornada_mod.cerrar_dia(jefe)
    cerrada = query_one("SELECT estado FROM jornadas WHERE id = %s", (jornada["id"],))
    _check(cerrada["estado"] == "CERRADO", "tras cerrar, la jornada debe estar CERRADO")

    aud = query_one(
        "SELECT observacion FROM auditoria_jornadas WHERE jornada_id = %s AND accion = 'CIERRE'",
        (jornada["id"],),
    )
    _check(aud is not None, "el cierre debe quedar auditado")
    _check(any(t in aud["observacion"] for t in ("2.380", "2,380", "2380")),
           f"la auditoria de cierre debe incluir el total del dia, vino: {aud['observacion']}")


# ---------------------- runner ----------------------

PRUEBAS = [
    ("abrir_dia inserta jornada + auditoria",   test_abrir_dia_inserta_jornada_y_auditoria),
    ("abrir_dia no duplica jornada existente",  test_abrir_dia_no_duplica_si_ya_existe),
    ("vendedor no puede abrir el dia",          test_vendedor_no_puede_abrir_dia),
    ("HU9 cerrar_dia actualiza estado + audit", test_cerrar_dia_actualiza_estado_y_auditoria),
    ("HU9 no se cierra jornada inexistente",    test_no_se_puede_cerrar_dia_inexistente),
    ("HU9 vendedor no puede cerrar el dia",     test_vendedor_no_puede_cerrar_dia),
    ("HU9 consolidar_dia agrega ventas",        test_consolidar_dia_agrega_ventas),
    ("HU9 consolidar_dia sin ventas da cero",   test_consolidar_dia_sin_ventas_da_cero),
    ("HU9 flujo apertura -> ventas -> cierre",  test_flujo_completo_apertura_ventas_cierre),
]


def main() -> int:
    print("=" * 60)
    print("  Pruebas funcionales - HU8 apertura / HU9 cierre y consolidacion")
    print("=" * 60)

    if not test_connection():
        print("\n  No hay conexion con la BD. Aborto.")
        print("  Verifica .env y que MySQL este corriendo.")
        return 1

    ok = 0
    try:
        for nombre, fn in PRUEBAS:
            if _run(nombre, fn):
                ok += 1
    finally:
        # Dejar la BD limpia pase lo que pase.
        _limpiar_jornada_hoy()

    total = len(PRUEBAS)
    print("-" * 60)
    print(f"  Resultado: {ok}/{total} pruebas pasaron")
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
