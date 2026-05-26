"""
Menu principal del rol Vendedor.
HU1 - Tarea: Implementar menu principal del rol vendedor en consola.
Autor: Matias Lopez

Las opciones que aparecen son SOLO las del vendedor (NO incluye jefe ni admin).
Las implementaciones de cada accion (HU2-HU5) las hace el resto del equipo,
aqui dejamos los stubs para que el menu compile y se navegue.
"""
from __future__ import annotations

from src.auth import Usuario
from src.menus.comun import encabezado, leer_opcion, limpiar, pausar


def _stub(nombre_hu: str) -> None:
    print()
    print(f"  [pendiente] {nombre_hu}")
    print("  Esta funcion la implementa otro miembro del equipo en su sprint.")
    pausar()


def menu_vendedor(usuario: Usuario) -> None:
    """Loop principal del vendedor. Vuelve cuando elige 'cerrar sesion'."""
    while True:
        limpiar()
        encabezado(
            "BAZAR LOS MONITOS DE LA NONA - Vendedor",
            f"Sesion: {usuario.nombre_completo} ({usuario.username})",
        )
        print("  1. Registrar nueva venta")
        print("  2. Buscar producto (SKU / nombre)")
        print("  3. Generar boleta")
        print("  4. Generar factura")
        print("  0. Cerrar sesion")
        print("-" * 60)

        op = leer_opcion({"1", "2", "3", "4", "0"})
        if op == "1":
            _stub("HU2 - Registrar venta (Isaias)")
        elif op == "2":
            _stub("HU3 - Buscar productos (Mario)")
        elif op == "3":
            _stub("HU4 - Generar boleta (Mario)")
        elif op == "4":
            _stub("HU5 - Generar factura (Isaias)")
        elif op == "0":
            print("\n  Cerrando sesion del vendedor...")
            return
