"""
Menu principal del rol Vendedor.
HU1 - Tarea: Implementar menu principal del rol vendedor en consola.
Autor: Matias Lopez
"""
from __future__ import annotations

from src.auth import Usuario
from src.menus.comun import encabezado, leer_opcion, limpiar, pausar
from src.menus.registrar_venta import iniciar_venta, buscar_producto_para_venta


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
            iniciar_venta(usuario)
        elif op == "2":
            buscar_producto_para_venta()
        elif op == "3":
            iniciar_venta(usuario, "BOLETA")   # HU4 - Generar boleta
        elif op == "4":
            iniciar_venta(usuario, "FACTURA")  # HU5 - Generar factura
        elif op == "0":
            print("\n  Cerrando sesion del vendedor...")
            return
