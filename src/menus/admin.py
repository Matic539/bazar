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


class PermisoDenegado(Exception):
    """Se levanta cuando se invoca el menu admin sin ser admin."""


def _asegurar_admin(usuario: Usuario) -> None:
    """HU12 - Validar permisos del rol admin sobre cada opcion del menu."""
    if usuario.rol != ROL_ADMIN:
        raise PermisoDenegado(
            f"Acceso denegado: el rol '{usuario.rol}' no puede entrar al menu admin."
        )


def _stub(nombre_hu: str) -> None:
    print()
    print(f"  [pendiente] {nombre_hu}")
    print("  Esta funcion la implementa otro miembro del equipo en su sprint.")
    pausar()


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
            _stub("HU13 - Gestion de usuarios CRUD (Isaias)")
        elif op == "2":
            _stub("HU13 - Listado de usuarios por rol (Isaias)")
        elif op == "0":
            print("\n  Cerrando sesion del administrador...")
            return
