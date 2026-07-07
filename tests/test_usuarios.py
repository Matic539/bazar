"""
Pruebas CRUD de gestion de usuarios.
HU13 - Crear / editar / eliminar usuarios, hash SHA-256 y restriccion
       al rol Administrador. (Isaias Baeza)

Como correr:
    python -m tests.test_usuarios
"""
from __future__ import annotations

import sys
import traceback
from datetime import date
from typing import Callable

from src.auth import (
    ROL_ADMIN,
    ROL_VENDEDOR,
    Usuario,
    autenticar,
    hash_password,
)
from src.db import execute, query_one, test_connection
from src.menus import registrar_venta as rv
from src.menus import usuarios as usr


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

PREFIJO_USER = "tstu_"
PREFIJO_SKU = "TSTU-"
FECHA_TEST = date(2097, 12, 31)  # fecha lejana, exclusiva de estas pruebas

ROL_ID_VENDEDOR = 3
ROL_ID_JEFE = 2


def _limpiar() -> None:
    """Borra todo lo creado por estas pruebas (orden por FKs)."""
    fila = query_one("SELECT id FROM jornadas WHERE fecha = %s", (FECHA_TEST,))
    if fila:
        execute("DELETE FROM ventas WHERE jornada_id = %s", (fila["id"],))
        execute("DELETE FROM jornadas WHERE id = %s", (fila["id"],))
    execute("DELETE FROM productos WHERE sku LIKE %s", (PREFIJO_SKU + "%",))
    execute("DELETE FROM usuarios WHERE username LIKE %s", (PREFIJO_USER + "%",))


# -------------------------- pruebas --------------------------

def test_crear_usuario_persistido_con_hash():
    """crear_usuario inserta el usuario con la password hasheada (SHA-256)."""
    uid = usr.crear_usuario("Usuario Test Uno", PREFIJO_USER + "uno", ROL_ID_VENDEDOR, "clave123")
    fila = query_one("SELECT * FROM usuarios WHERE id = %s", (uid,))
    _check(fila is not None, "el usuario debe existir en la BD")
    _check(fila["password"] == hash_password("clave123"),
           "la password debe persistirse como hash SHA-256, no en texto plano")
    _check(fila["password"] != "clave123", "la password no debe guardarse en claro")
    _check(bool(fila["estado"]), "el usuario nuevo debe quedar activo")


def test_usuario_creado_puede_autenticar():
    """El usuario creado por HU13 debe poder iniciar sesion (integra con HU1)."""
    user = autenticar(PREFIJO_USER + "uno", "clave123")
    _check(user is not None, "el usuario creado debe autenticar con su password")
    _check(user.rol == ROL_VENDEDOR, f"el rol debe ser Vendedor, fue {user.rol}")


def test_username_duplicado_rechazado():
    """No se puede crear dos usuarios con el mismo username."""
    try:
        usr.crear_usuario("Duplicado", PREFIJO_USER + "uno", ROL_ID_VENDEDOR, "clave123")
        raise AssertionError("debio lanzar ValueError por username duplicado")
    except ValueError:
        pass


def test_validaciones_de_creacion():
    """Campos vacios, password corta y rol inexistente deben rechazarse."""
    for args in [
        ("", PREFIJO_USER + "x", ROL_ID_VENDEDOR, "clave123"),   # sin nombre
        ("Nombre", "", ROL_ID_VENDEDOR, "clave123"),             # sin username
        ("Nombre", PREFIJO_USER + "x", ROL_ID_VENDEDOR, "abc"),  # password corta
        ("Nombre", PREFIJO_USER + "x", 9999, "clave123"),        # rol inexistente
    ]:
        try:
            usr.crear_usuario(*args)
            raise AssertionError(f"debio rechazar {args}")
        except ValueError:
            pass


def test_editar_nombre_y_rol():
    """editar_usuario actualiza nombre y rol (UPDATE parcial)."""
    fila = query_one("SELECT id FROM usuarios WHERE username = %s", (PREFIJO_USER + "uno",))
    ok = usr.editar_usuario(fila["id"], nombre_completo="Usuario Editado", rol_id=ROL_ID_JEFE)
    _check(ok, "editar_usuario debe reportar exito")
    tras = usr.obtener_usuario(fila["id"])
    _check(tras["nombre_completo"] == "Usuario Editado", f"nombre: {tras['nombre_completo']}")
    _check(tras["rol_id"] == ROL_ID_JEFE, f"rol_id: {tras['rol_id']}")


def test_editar_password_rehashea():
    """Al cambiar la password se persiste el nuevo hash y permite autenticar."""
    fila = query_one("SELECT id FROM usuarios WHERE username = %s", (PREFIJO_USER + "uno",))
    usr.editar_usuario(fila["id"], password="nueva456")
    tras = query_one("SELECT password FROM usuarios WHERE id = %s", (fila["id"],))
    _check(tras["password"] == hash_password("nueva456"), "debe guardarse el hash nuevo")
    _check(autenticar(PREFIJO_USER + "uno", "clave123") is None,
           "la password antigua ya no debe servir")


def test_desactivar_bloquea_login():
    """Un usuario con estado = FALSE no debe poder iniciar sesion."""
    fila = query_one("SELECT id FROM usuarios WHERE username = %s", (PREFIJO_USER + "uno",))
    usr.editar_usuario(fila["id"], estado=False)
    _check(autenticar(PREFIJO_USER + "uno", "nueva456") is None,
           "un usuario inactivo no debe autenticar")


def test_eliminar_usuario_sin_historial():
    """Un usuario sin ventas/jornadas se elimina fisicamente (DELETE)."""
    uid = usr.crear_usuario("Usuario Borrable", PREFIJO_USER + "dos", ROL_ID_VENDEDOR, "clave123")
    resultado = usr.eliminar_usuario(uid)
    _check(resultado == "ELIMINADO", f"debe eliminarse, resultado: {resultado}")
    _check(query_one("SELECT id FROM usuarios WHERE id = %s", (uid,)) is None,
           "el usuario no debe seguir en la BD")


def test_eliminar_usuario_con_ventas_lo_desactiva():
    """Si el usuario tiene ventas (FK RESTRICT), se desactiva en vez de borrar."""
    uid = usr.crear_usuario("Usuario Con Ventas", PREFIJO_USER + "tres", ROL_ID_VENDEDOR, "clave123")

    jefe = query_one("SELECT id FROM usuarios WHERE username = 'jefe'")
    jid = execute(
        "INSERT INTO jornadas (fecha, estado, supervisor_id) VALUES (%s, 'ABIERTO', %s)",
        (FECHA_TEST, jefe["id"]),
    )
    pid = execute(
        "INSERT INTO productos (sku, nombre, precio) VALUES (%s, %s, %s)",
        (PREFIJO_SKU + "P1", "Producto Usuarios Test", 500),
    )
    venta = rv.Venta(uid, jid)
    venta.agregar_detalle(
        {"id": pid, "sku": PREFIJO_SKU + "P1", "nombre": "Producto Usuarios Test", "precio": 500}, 1
    )
    rv.guardar_venta(venta)

    resultado = usr.eliminar_usuario(uid)
    _check(resultado == "DESACTIVADO", f"debe desactivarse, resultado: {resultado}")
    fila = query_one("SELECT estado FROM usuarios WHERE id = %s", (uid,))
    _check(fila is not None and not fila["estado"],
           "el usuario debe seguir en la BD pero inactivo")


def test_eliminar_usuario_inexistente():
    """Eliminar un id inexistente debe lanzar ValueError."""
    try:
        usr.eliminar_usuario(99999999)
        raise AssertionError("debio lanzar ValueError por usuario inexistente")
    except ValueError:
        pass


def test_listar_usuarios_por_rol():
    """El listado filtrado por rol solo trae usuarios de ese rol."""
    filas = usr.listar_usuarios(ROL_ID_VENDEDOR)
    _check(len(filas) > 0, "debe haber al menos un vendedor")
    _check(all(f["rol_id"] == ROL_ID_VENDEDOR for f in filas),
           "todas las filas deben ser del rol filtrado")
    usernames = {f["username"] for f in filas}
    _check(PREFIJO_USER + "tres" in usernames, "el vendedor de prueba debe aparecer")


def test_modulo_restringido_al_admin():
    """menu_usuarios debe rechazar a un usuario que no es Administrador."""
    intruso = Usuario(id=0, nombre_completo="Intruso", username="intruso",
                      rol=ROL_VENDEDOR, rol_id=ROL_ID_VENDEDOR)
    try:
        usr.menu_usuarios(intruso)
        raise AssertionError("debio lanzar PermisoDenegado")
    except usr.PermisoDenegado:
        pass


def test_admin_si_puede_validar():
    """_asegurar_admin no debe lanzar para un Administrador."""
    admin = Usuario(id=0, nombre_completo="Admin", username="a",
                    rol=ROL_ADMIN, rol_id=1)
    usr._asegurar_admin(admin)  # no debe lanzar


# ---------------------- runner ----------------------

PRUEBAS = [
    ("crear_usuario persiste con hash SHA-256",   test_crear_usuario_persistido_con_hash),
    ("usuario creado puede iniciar sesion",       test_usuario_creado_puede_autenticar),
    ("username duplicado es rechazado",           test_username_duplicado_rechazado),
    ("validaciones de creacion",                  test_validaciones_de_creacion),
    ("editar nombre y rol",                       test_editar_nombre_y_rol),
    ("editar password re-hashea",                 test_editar_password_rehashea),
    ("usuario desactivado no inicia sesion",      test_desactivar_bloquea_login),
    ("eliminar usuario sin historial (DELETE)",   test_eliminar_usuario_sin_historial),
    ("eliminar con ventas -> desactivar",         test_eliminar_usuario_con_ventas_lo_desactiva),
    ("eliminar usuario inexistente falla",        test_eliminar_usuario_inexistente),
    ("listar usuarios por rol",                   test_listar_usuarios_por_rol),
    ("modulo restringido al rol admin",           test_modulo_restringido_al_admin),
    ("el admin si pasa la validacion",            test_admin_si_puede_validar),
]


def main() -> int:
    print("=" * 60)
    print("  Pruebas CRUD - HU13 gestion de usuarios")
    print("=" * 60)

    if not test_connection():
        print("\n  No hay conexion con la BD. Aborto.")
        print("  Verifica .env y que MySQL este corriendo.")
        return 1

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
