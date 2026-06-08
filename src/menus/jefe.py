"""
Menu principal del rol Jefe de Ventas.
HU6 - Implementacion del menu de gestion para el Jefe de Ventas.
"""
from __future__ import annotations

from src.auth import Usuario
from src.menus.comun import encabezado, leer_opcion, limpiar, pausar
from src.menus.jornada import menu_jornada
from src.menus.productos import menu_productos

def _stub(nombre_tarea: str) -> None:
    """Muestra un mensaje temporal para las opciones en desarrollo."""
    print()
    print(f"  [pendiente] {nombre_tarea}")
    print("  Esta funcion se implementara en las proximas historias de usuario.")
    pausar()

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
            _stub("Generacion de Informes y Estadisticas")
        elif op == "0":
            print("\n  Cerrando sesion del Jefe de Ventas...")
            return