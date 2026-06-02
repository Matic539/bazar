"""
Pruebas funcionales del flujo de apertura de jornada.
HU8.4 - Pruebas funcionales del flujo de apertura contra la BD.
Autor: equipo Bazar (tarea de Mario Aguirre).
"""
from __future__ import annotations

import sys
import traceback
from datetime import date
from typing import Callable

from src.auth import Usuario, ROL_JEFE, ROL_VENDEDOR
from src.db import execute, query_one, test_connection
from src.menus import jornada as jornada_mod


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


def _limpiar_jornada_hoy() -> None:
    """Borra la jornada de hoy y su auditoria (auditoria primero por la FK)."""
    hoy = date.today()
    fila = query_one("SELECT id FROM jornadas WHERE fecha = %s", (hoy,))
    if fila:
        execute("DELETE FROM auditoria_jornadas WHERE jornada_id = %s", (fila["id"],))
        execute("DELETE FROM jornadas WHERE id = %s", (fila["id"],))


# Silenciar el pausar() interactivo durante las pruebas.
jornada_mod.pausar = lambda *a, **k: None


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


# ---------------------- runner ----------------------

PRUEBAS = [
    ("abrir_dia inserta jornada + auditoria",  test_abrir_dia_inserta_jornada_y_auditoria),
    ("abrir_dia no duplica jornada existente",  test_abrir_dia_no_duplica_si_ya_existe),
    ("vendedor no puede abrir el dia",          test_vendedor_no_puede_abrir_dia),
]


def main() -> int:
    print("=" * 60)
    print("  Pruebas funcionales - HU8 apertura de jornada")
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
