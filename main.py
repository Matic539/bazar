"""
Punto de entrada de la app del bazar.
HU1 / HU6 / HU12 - Login y despacho de menu segun rol.
Autor: Matias Lopez

Uso:
    python main.py
"""
from __future__ import annotations

import getpass
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.auth import autenticar, ROL_ADMIN, ROL_JEFE, ROL_VENDEDOR
from src.db import DBConfigError, DBConnectionError, test_connection
from src.menus.admin import menu_admin
from src.menus.comun import encabezado, limpiar, pausar
from src.menus.jefe import menu_jefe
from src.menus.vendedor import menu_vendedor


MAX_INTENTOS = 3


def _leer_credenciales() -> tuple[str, str]:
    username = input("Usuario: ").strip()
    # getpass oculta lo que escribe el usuario; si no es soportado, cae a input.
    try:
        password = getpass.getpass("Password: ")
    except Exception:
        password = input("Password: ")
    return username, password


def _pantalla_login():
    """
    Muestra la pantalla de inicio.
    Retorna:
      - Usuario  si el login fue exitoso.
      - 'SALIR'  si el usuario eligio salir del programa.
      - None     si agoto los intentos o hubo error de BD.
    """
    limpiar()
    encabezado("BAZAR LOS MONITOS DE LA NONA", "Sistema de Ventas - Inicio de sesion")
    print("  1. Iniciar sesion")
    print("  0. Salir del programa")
    print("-" * 60)

    while True:
        op = input("Opcion: ").strip()
        if op == "0":
            return "SALIR"
        if op == "1":
            break
        print("  Opcion invalida. Ingresa 1 para iniciar sesion o 0 para salir.")

    print()
    for intento in range(1, MAX_INTENTOS + 1):
        username, password = _leer_credenciales()
        try:
            user = autenticar(username, password)
        except (DBConfigError, DBConnectionError) as e:
            print(f"\n  ERROR de BD: {e}")
            pausar()
            return None
        if user:
            return user
        restantes = MAX_INTENTOS - intento
        if restantes:
            print(f"  Credenciales invalidas. Intentos restantes: {restantes}\n")
        else:
            print("  Demasiados intentos fallidos. Volviendo al menu de inicio.")
            pausar()
    return None


def _despachar(user) -> None:
    """Restringe opciones segun rol al iniciar sesion (HU6 / HU12)."""
    if user.rol == ROL_VENDEDOR:
        menu_vendedor(user)
    elif user.rol == ROL_JEFE:
        menu_jefe(user)
    elif user.rol == ROL_ADMIN:
        menu_admin(user)
    else:
        print(f"  Rol desconocido: {user.rol}. Contacta al administrador.")
        pausar()


def main() -> int:
    if not test_connection():
        limpiar()
        encabezado("BAZAR LOS MONITOS DE LA NONA", "Error de conexion")
        print("\n  No hay conexion con la BD. Revisa .env y que MySQL este corriendo.")
        return 1

    # Loop principal: cada cierre de sesion vuelve aqui hasta que el usuario
    # elige salir desde la pantalla de login.
    while True:
        resultado = _pantalla_login()
        if resultado == "SALIR":
            limpiar()
            print("  Gracias por usar el sistema. Hasta luego!\n")
            return 0
        if resultado is None:
            # error o intentos agotados -> volver a mostrar login
            continue

        user = resultado
        print(f"\n  Bienvenido(a) {user.nombre_completo}. Rol: {user.rol}")
        pausar()
        _despachar(user)
        # Al volver del menu del rol, el while vuelve al login.


if __name__ == "__main__":
    sys.exit(main())
