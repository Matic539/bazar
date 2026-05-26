"""Utilidades compartidas por todos los menus de consola."""
from __future__ import annotations

import os
from typing import Iterable


def limpiar():
    """Limpia la pantalla (Windows / Unix)."""
    os.system("cls" if os.name == "nt" else "clear")


def encabezado(titulo: str, subtitulo: str = "") -> None:
    """Imprime un encabezado consistente para los menus."""
    print("=" * 60)
    print(f"  {titulo}")
    if subtitulo:
        print(f"  {subtitulo}")
    print("=" * 60)


def pausar(msg: str = "Presiona Enter para continuar...") -> None:
    input(msg)


def leer_opcion(opciones_validas: Iterable[str], prompt: str = "Opcion: ") -> str:
    """Pide una opcion hasta que el usuario ingrese una valida."""
    validas = {str(o).strip() for o in opciones_validas}
    while True:
        op = input(prompt).strip()
        if op in validas:
            return op
        print(f"  Opcion invalida. Validas: {', '.join(sorted(validas))}")
