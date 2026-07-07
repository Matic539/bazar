"""
Menu principal del rol Jefe de Ventas.
HU6 - Implementacion del menu de gestion para el Jefe de Ventas.
"""
from __future__ import annotations

from src.auth import Usuario
from src.menus.comun import encabezado, leer_opcion, limpiar
from src.menus.informes import menu_informes
from src.menus.jornada import menu_jornada
from src.menus.productos import menu_productos


def menu_jefe(usuario: Usuario) -> None:
    """Loop principal del Jefe de Ventas."""
    while True:
        limpiar()
        encabezado(
            "BAZAR LOS MONITOS DE LA NONA - Jefe de Ventas",
            f"Sesion: {usuario.nombre_completo} ({usuario.username})"
        )
        print("  1. Apertura y Cierre de Jornada")
        print("  2. Gestion de Productos (Catalogo)")
        print("  3. Ver Informes de Ventas")
        print("  0. Cerrar sesion")
        print("-" * 60)

        op = leer_opcion({"1", "2", "3", "0"})

        if op == "1":
            menu_jornada(usuario)
        elif op == "2":
            menu_productos(usuario)
        elif op == "3":
            menu_informes(usuario)  # HU10 / HU11
        elif op == "0":
            print("\n  Cerrando sesion del Jefe de Ventas...")
            return
