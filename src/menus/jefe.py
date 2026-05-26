"""
Menu principal del rol Jefe de Ventas.
HU6 - Esta historia es responsabilidad de Isaias Baeza.
Dejo aqui un stub para que el dispatcher del login funcione end-to-end
aunque su menu aun no este implementado.
"""
from __future__ import annotations

from src.auth import Usuario
from src.menus.comun import encabezado, pausar


def menu_jefe(usuario: Usuario) -> None:
    encabezado(
        "BAZAR LOS MONITOS DE LA NONA - Jefe de Ventas",
        f"Sesion: {usuario.nombre_completo} ({usuario.username})",
    )
    print("\n  [pendiente] HU6 - Menu del jefe lo implementa Isaias.")
    pausar()
