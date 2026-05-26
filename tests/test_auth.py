"""
Pruebas de integracion del login.
HU1.4 - Pruebas: credenciales validas, invalidas y manejo de errores.
Autor: Matias Lopez

REQUISITOS para correr:
  1. MySQL corriendo con la BD 'bazar_monitos' creada.
  2. Ejecutado sql/seed_usuarios_demo.sql (deja admin/jefe/vende con passwords).
  3. .env apuntando a esa BD.

Como correr:
  python -m tests.test_auth
"""
from __future__ import annotations

import sys
import traceback
from typing import Callable

from src.auth import (
    ROL_ADMIN,
    ROL_JEFE,
    ROL_VENDEDOR,
    autenticar,
    hash_password,
)
from src.db import DBConnectionError, test_connection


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


# -------------------------- pruebas --------------------------

def test_hash_password_es_determinista_y_sha256():
    h1 = hash_password("hola")
    h2 = hash_password("hola")
    _check(h1 == h2, "hash debe ser determinista")
    _check(len(h1) == 64, "hash sha-256 debe tener 64 chars hex")
    _check(h1 != hash_password("hola "), "espacios cambian el hash (no se trimea password)")


def test_login_admin_ok():
    u = autenticar("admin", "admin123")
    _check(u is not None, "admin/admin123 deberia autenticar")
    _check(u.rol == ROL_ADMIN, f"rol debe ser '{ROL_ADMIN}', vino '{u.rol}'")
    _check(u.es_admin and not u.es_jefe and not u.es_vendedor, "flags de rol incorrectas")


def test_login_jefe_ok():
    u = autenticar("jefe", "jefe123")
    _check(u is not None, "jefe/jefe123 deberia autenticar")
    _check(u.rol == ROL_JEFE, f"rol debe ser '{ROL_JEFE}'")
    _check(u.es_jefe, "flag es_jefe debe ser True")


def test_login_vendedor_ok():
    u = autenticar("vende", "vende123")
    _check(u is not None, "vende/vende123 deberia autenticar")
    _check(u.rol == ROL_VENDEDOR, f"rol debe ser '{ROL_VENDEDOR}'")
    _check(u.es_vendedor, "flag es_vendedor debe ser True")


def test_password_incorrecto_devuelve_none():
    _check(autenticar("admin", "incorrecto") is None,
           "password incorrecto NO debe autenticar")


def test_usuario_inexistente_devuelve_none():
    _check(autenticar("no_existe_xyz", "lo_que_sea") is None,
           "usuario inexistente NO debe autenticar")


def test_strings_vacios_devuelven_none():
    _check(autenticar("", "") is None, "vacios deben rechazarse")
    _check(autenticar("admin", "") is None, "password vacio debe rechazarse")
    _check(autenticar("", "admin123") is None, "usuario vacio debe rechazarse")


def test_username_se_trimea():
    # los espacios al inicio/fin del username no deben romper el login.
    _check(autenticar("  admin  ", "admin123") is not None,
           "trim del username debe funcionar")


def test_error_conexion_se_propaga_como_excepcion():
    """
    Si la BD esta caida, autenticar() debe levantar DBConnectionError,
    no devolver silenciosamente None (asi main.py puede mostrar el error real).
    Simulamos el fallo con un host invalido temporal.
    """
    import os
    from src import db as db_mod  # noqa
    original = os.environ.get("DB_HOST")
    try:
        os.environ["DB_HOST"] = "host_que_no_existe_12345"
        # Forzar relectura: la conexion se abre por cada query, asi que basta.
        raised = False
        try:
            autenticar("admin", "admin123")
        except DBConnectionError:
            raised = True
        _check(raised, "se esperaba DBConnectionError con host invalido")
    finally:
        if original is None:
            os.environ.pop("DB_HOST", None)
        else:
            os.environ["DB_HOST"] = original


# ---------------------- runner ----------------------

PRUEBAS = [
    ("hash_password determinista y SHA-256", test_hash_password_es_determinista_y_sha256),
    ("login admin OK",                       test_login_admin_ok),
    ("login jefe OK",                        test_login_jefe_ok),
    ("login vendedor OK",                    test_login_vendedor_ok),
    ("password incorrecto -> None",          test_password_incorrecto_devuelve_none),
    ("usuario inexistente -> None",          test_usuario_inexistente_devuelve_none),
    ("strings vacios -> None",               test_strings_vacios_devuelven_none),
    ("trim de username",                     test_username_se_trimea),
    ("error de conexion se propaga",         test_error_conexion_se_propaga_como_excepcion),
]


def main() -> int:
    print("=" * 60)
    print("  Pruebas de integracion - HU1 login")
    print("=" * 60)

    if not test_connection():
        print("\n  No hay conexion con la BD. Aborto.")
        print("  Verifica .env y que MySQL este corriendo.")
        return 1

    ok = 0
    for nombre, fn in PRUEBAS:
        if _run(nombre, fn):
            ok += 1

    total = len(PRUEBAS)
    print("-" * 60)
    print(f"  Resultado: {ok}/{total} pruebas pasaron")
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
