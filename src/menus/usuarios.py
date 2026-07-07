"""
Modulo de gestion de usuarios.
HU13 - Como un administrador, necesito gestionar usuarios, con la finalidad
       de controlar el acceso y roles del sistema. (Isaias Baeza)

Diseño:
- Capa de datos pura (crear/editar/eliminar/listar) para poder probarla.
- Passwords SIEMPRE se persisten con hash SHA-256 (src.auth.hash_password).
- El modulo completo esta restringido al rol Administrador.
- Si el usuario tiene historial (ventas/jornadas con FK RESTRICT) no se
  puede borrar fisicamente: se ofrece desactivarlo (estado = FALSE).
"""
from __future__ import annotations

from src.auth import ROL_ADMIN, Usuario, hash_password
from src.db import (
    DBConfigError,
    DBConnectionError,
    execute,
    query_all,
    query_one,
)
from src.menus.comun import encabezado, leer_opcion, limpiar, pausar


class PermisoDenegado(Exception):
    """Se levanta si un rol distinto de Administrador usa este modulo."""


def _asegurar_admin(usuario: Usuario) -> None:
    if usuario.rol != ROL_ADMIN:
        raise PermisoDenegado(
            f"Acceso denegado: el rol '{usuario.rol}' no puede gestionar usuarios."
        )


# ---------------------------------------------------------------------------
# Capa de datos (sin input/print, para pruebas)
# ---------------------------------------------------------------------------
def listar_roles() -> list[dict]:
    return query_all("SELECT id, nombre FROM roles ORDER BY id")


def listar_usuarios(rol_id: int | None = None) -> list[dict]:
    """Listado de usuarios; si se indica rol_id, filtra por ese rol."""
    sql = """
        SELECT u.id, u.nombre_completo, u.username, u.estado,
               u.rol_id, r.nombre AS rol
        FROM   usuarios u
        JOIN   roles r ON r.id = u.rol_id
    """
    params: tuple = ()
    if rol_id is not None:
        sql += " WHERE u.rol_id = %s"
        params = (rol_id,)
    sql += " ORDER BY r.id, u.nombre_completo"
    return query_all(sql, params)


def obtener_usuario(user_id: int) -> dict | None:
    return query_one(
        """
        SELECT u.id, u.nombre_completo, u.username, u.estado,
               u.rol_id, r.nombre AS rol
        FROM   usuarios u
        JOIN   roles r ON r.id = u.rol_id
        WHERE  u.id = %s
        """,
        (user_id,),
    )


def crear_usuario(nombre_completo: str, username: str, rol_id: int, password: str) -> int:
    """
    HU13: INSERT de un usuario nuevo con password hasheada (SHA-256).
    Lanza ValueError si faltan datos o el username ya existe.
    Devuelve el id del usuario creado.
    """
    nombre_completo = (nombre_completo or "").strip()
    username = (username or "").strip().lower()
    if not nombre_completo or not username or not password:
        raise ValueError("Nombre, username y password son obligatorios.")
    if len(password) < 6:
        raise ValueError("La password debe tener al menos 6 caracteres.")
    if not query_one("SELECT id FROM roles WHERE id = %s", (rol_id,)):
        raise ValueError(f"No existe el rol con id {rol_id}.")
    if query_one("SELECT id FROM usuarios WHERE username = %s", (username,)):
        raise ValueError(f"El username '{username}' ya esta en uso.")

    return execute(
        """
        INSERT INTO usuarios (nombre_completo, username, password, rol_id, estado)
        VALUES (%s, %s, %s, %s, TRUE)
        """,
        (nombre_completo, username, hash_password(password), rol_id),
    )


def editar_usuario(
    user_id: int,
    nombre_completo: str | None = None,
    rol_id: int | None = None,
    password: str | None = None,
    estado: bool | None = None,
) -> bool:
    """
    HU13: UPDATE parcial del usuario (solo los campos entregados).
    La password, si viene, se persiste hasheada.
    Devuelve True si habia algo que actualizar y el usuario existe.
    """
    if not obtener_usuario(user_id):
        raise ValueError(f"No existe el usuario con id {user_id}.")

    campos, params = [], []
    if nombre_completo is not None and nombre_completo.strip():
        campos.append("nombre_completo = %s")
        params.append(nombre_completo.strip())
    if rol_id is not None:
        if not query_one("SELECT id FROM roles WHERE id = %s", (rol_id,)):
            raise ValueError(f"No existe el rol con id {rol_id}.")
        campos.append("rol_id = %s")
        params.append(rol_id)
    if password is not None and password != "":
        if len(password) < 6:
            raise ValueError("La password debe tener al menos 6 caracteres.")
        campos.append("password = %s")
        params.append(hash_password(password))
    if estado is not None:
        campos.append("estado = %s")
        params.append(bool(estado))

    if not campos:
        return False

    params.append(user_id)
    execute(f"UPDATE usuarios SET {', '.join(campos)} WHERE id = %s", tuple(params))
    return True


def eliminar_usuario(user_id: int) -> str:
    """
    HU13: elimina el usuario. Si tiene historial (FK RESTRICT en ventas /
    jornadas / auditoria), lo desactiva en su lugar.
    Devuelve 'ELIMINADO' o 'DESACTIVADO'.
    """
    if not obtener_usuario(user_id):
        raise ValueError(f"No existe el usuario con id {user_id}.")
    try:
        execute("DELETE FROM usuarios WHERE id = %s", (user_id,))
        return "ELIMINADO"
    except Exception:
        # FK RESTRICT: el usuario tiene ventas/jornadas asociadas.
        execute("UPDATE usuarios SET estado = FALSE WHERE id = %s", (user_id,))
        return "DESACTIVADO"


# ---------------------------------------------------------------------------
# Capa de consola
# ---------------------------------------------------------------------------
def _tabla_usuarios(usuarios: list[dict]) -> None:
    if not usuarios:
        print("\n  (Sin usuarios para mostrar)")
        return
    print()
    print(f"  {'ID':<4} {'NOMBRE':<26} {'USERNAME':<12} {'ROL':<16} {'ESTADO':<8}")
    print("  " + "-" * 68)
    for u in usuarios:
        estado = "Activo" if u["estado"] else "Inactivo"
        print(
            f"  {u['id']:<4} {u['nombre_completo'][:26]:<26} "
            f"{u['username'][:12]:<12} {u['rol'][:16]:<16} {estado:<8}"
        )


def _seleccionar_rol(prompt: str = "  Rol: ") -> int | None:
    roles = listar_roles()
    print("\n  Roles disponibles:")
    for r in roles:
        print(f"    {r['id']}. {r['nombre']}")
    ops = {str(r["id"]) for r in roles} | {"0"}
    op = leer_opcion(ops, prompt + "(0 cancela): ")
    return None if op == "0" else int(op)


def _flujo_crear() -> None:
    print("\n  NUEVO USUARIO (deja vacio el nombre para cancelar)")
    nombre = input("  Nombre completo: ").strip()
    if not nombre:
        return
    username = input("  Username: ").strip()
    rol_id = _seleccionar_rol()
    if rol_id is None:
        return
    password = input("  Password (min 6 caracteres): ").strip()
    try:
        nuevo_id = crear_usuario(nombre, username, rol_id, password)
        print(f"\n  OK: usuario '{username}' creado con id {nuevo_id}.")
    except ValueError as e:
        print(f"\n  ERROR: {e}")


def _flujo_listar() -> None:
    print("\n  1. Todos los usuarios")
    print("  2. Filtrar por rol")
    op = leer_opcion({"1", "2"})
    rol_id = None
    if op == "2":
        rol_id = _seleccionar_rol("  Rol a listar: ")
        if rol_id is None:
            return
    _tabla_usuarios(listar_usuarios(rol_id))


def _pedir_id() -> int | None:
    valor = input("\n  ID del usuario (vacio cancela): ").strip()
    if not valor:
        return None
    if not valor.isdigit():
        print("  Debe ingresar un numero.")
        return _pedir_id()
    return int(valor)


def _flujo_editar() -> None:
    _tabla_usuarios(listar_usuarios())
    user_id = _pedir_id()
    if user_id is None:
        return
    actual = obtener_usuario(user_id)
    if not actual:
        print(f"\n  ERROR: no existe el usuario con id {user_id}.")
        return

    print(f"\n  Editando a: {actual['nombre_completo']} ({actual['username']})")
    print("  Deja vacio cualquier campo para no modificarlo.")
    nombre = input(f"  Nombre [{actual['nombre_completo']}]: ").strip() or None
    print(f"  Rol actual: {actual['rol']}")
    cambiar_rol = leer_opcion({"s", "n"}, "  Cambiar rol? (s/n): ")
    rol_id = _seleccionar_rol("  Nuevo rol: ") if cambiar_rol == "s" else None
    password = input("  Nueva password (vacio = mantener): ").strip() or None
    estado_op = leer_opcion({"1", "2", "0"}, "  Estado: 1=Activo, 2=Inactivo, 0=mantener: ")
    estado = {"1": True, "2": False}.get(estado_op)

    try:
        if editar_usuario(user_id, nombre, rol_id, password, estado):
            print("\n  OK: usuario actualizado.")
        else:
            print("\n  No se modifico ningun campo.")
    except ValueError as e:
        print(f"\n  ERROR: {e}")


def _flujo_eliminar(admin: Usuario) -> None:
    _tabla_usuarios(listar_usuarios())
    user_id = _pedir_id()
    if user_id is None:
        return
    if user_id == admin.id:
        print("\n  ERROR: no puedes eliminar tu propia cuenta de administrador.")
        return
    objetivo = obtener_usuario(user_id)
    if not objetivo:
        print(f"\n  ERROR: no existe el usuario con id {user_id}.")
        return

    conf = leer_opcion(
        {"s", "n"},
        f"  Confirmas eliminar a '{objetivo['username']}'? (s/n): ",
    )
    if conf != "s":
        print("\n  Operacion cancelada.")
        return
    try:
        resultado = eliminar_usuario(user_id)
        if resultado == "ELIMINADO":
            print(f"\n  OK: usuario '{objetivo['username']}' eliminado.")
        else:
            print(
                f"\n  AVISO: '{objetivo['username']}' tiene historial de ventas o "
                "jornadas, por lo que fue DESACTIVADO en lugar de eliminado."
            )
    except ValueError as e:
        print(f"\n  ERROR: {e}")


def menu_usuarios(usuario: Usuario) -> None:
    """Loop principal de gestion de usuarios (solo Administrador)."""
    _asegurar_admin(usuario)

    while True:
        limpiar()
        encabezado(
            "BAZAR LOS MONITOS - Gestion de Usuarios",
            f"Sesion: {usuario.nombre_completo} ({usuario.username})",
        )
        print("  1. Crear usuario")
        print("  2. Listar usuarios (todos o por rol)")
        print("  3. Editar usuario")
        print("  4. Eliminar / desactivar usuario")
        print("  0. Volver")
        print("-" * 60)

        op = leer_opcion({"1", "2", "3", "4", "0"})
        _asegurar_admin(usuario)  # validacion redundante por opcion (HU12/HU13)

        try:
            if op == "1":
                _flujo_crear()
            elif op == "2":
                _flujo_listar()
            elif op == "3":
                _flujo_editar()
            elif op == "4":
                _flujo_eliminar(usuario)
            elif op == "0":
                return
        except (DBConfigError, DBConnectionError) as e:
            print(f"\n  ERROR de BD: {e}")
        pausar()
