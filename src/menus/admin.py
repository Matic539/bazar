"""
Menu principal del rol Administrador.
HU12 - Tareas: Implementar menu del admin + validar permisos.
Autor: Matias Lopez

El admin NO puede vender ni abrir/cerrar dia (esas son de jefe / vendedor).
Solo gestiona usuarios y configuracion.
"""
from __future__ import annotations

from src.auth import Usuario, ROL_ADMIN
from src.menus.comun import encabezado, leer_opcion, limpiar, pausar
from src.menus.usuarios import (
    _seleccionar_rol,
    _tabla_usuarios,
    listar_usuarios,
    menu_usuarios,
)


class PermisoDenegado(Exception):
    """Se levanta cuando se invoca el menu admin sin ser admin."""


def _asegurar_admin(usuario: Usuario) -> None:
    """HU12 - Validar permisos del rol admin sobre cada opcion del menu."""
    if usuario.rol != ROL_ADMIN:
        raise PermisoDenegado(
            f"Acceso denegado: el rol '{usuario.rol}' no puede entrar al menu admin."
        )


def menu_admin(usuario: Usuario) -> None:
    """Loop principal del administrador."""
    _asegurar_admin(usuario)

    while True:
        limpiar()
        encabezado(
            "BAZAR LOS MONITOS DE LA NONA - Administrador",
            f"Sesion: {usuario.nombre_completo} ({usuario.username})",
        )
        print("  1. Gestion de usuarios")
        print("  2. Listar usuarios por rol")
        print("  0. Cerrar sesion")
        print("-" * 60)

        op = leer_opcion({"1", "2", "0"})
        # Validacion redundante "por opcion" segun la tarea de HU12.
        _asegurar_admin(usuario)

        if op == "1":
            menu_usuarios(usuario)  # HU13 - CRUD de usuarios
        elif op == "2":
            # HU13 - Listado rapido de usuarios filtrado por rol.
            rol_id = _seleccionar_rol("  Rol a listar: ")
            if rol_id is not None:
                _tabla_usuarios(listar_usuarios(rol_id))
            pausar()
        elif op == "0":
            print("\n  Cerrando sesion del administrador...")
            return
