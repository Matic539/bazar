"""
Modulo de conexion a MySQL.
HU1 - Tarea: Configurar conexion Python <-> MySQL
Autor: Matias Lopez
http://localhost/phpmyadmin

Uso:
    from src.db import get_connection, query_one, query_all, execute

    user = query_one("SELECT * FROM usuarios WHERE username = %s", ("admin",))
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Any, Iterable, Optional

import mysql.connector
from mysql.connector import Error as MySQLError
from dotenv import load_dotenv

# Cargar variables desde .env (si existe)
load_dotenv()


class DBConfigError(Exception):
    """Falta alguna variable de entorno requerida."""


class DBConnectionError(Exception):
    """No se pudo establecer conexion con MySQL."""


def _get_config() -> dict:
    """Lee las credenciales desde variables de entorno."""
    cfg = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME", "bazar_monitos"),
        "charset": "utf8mb4",
        "use_unicode": True,
        "autocommit": False,
    }
    if not cfg["user"]:
        raise DBConfigError(
            "Falta DB_USER en .env. Copia .env.example a .env y completa credenciales."
        )
    return cfg


def get_connection():
    """
    Abre una conexion nueva a MySQL.
    Lanza DBConnectionError si falla.
    """
    try:
        return mysql.connector.connect(**_get_config())
    except MySQLError as e:
        raise DBConnectionError(f"No se pudo conectar a MySQL: {e}") from e


@contextmanager
def cursor(dictionary: bool = True, commit: bool = False):
    """
    Context manager que entrega un cursor listo para usar
    y se encarga de cerrar conexion/cursor.

    Args:
        dictionary: si True, las filas vienen como dict (columna -> valor).
        commit: si True, hace commit al salir sin excepcion.

    Ejemplo:
        with cursor() as cur:
            cur.execute("SELECT 1")
            print(cur.fetchone())
    """
    conn = get_connection()
    cur = conn.cursor(dictionary=dictionary)
    try:
        yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def query_one(sql: str, params: Optional[Iterable[Any]] = None) -> Optional[dict]:
    """Ejecuta un SELECT y devuelve la primera fila (dict) o None."""
    with cursor() as cur:
        cur.execute(sql, params or ())
        return cur.fetchone()


def query_all(sql: str, params: Optional[Iterable[Any]] = None) -> list[dict]:
    """Ejecuta un SELECT y devuelve todas las filas como lista de dicts."""
    with cursor() as cur:
        cur.execute(sql, params or ())
        return cur.fetchall()


def execute(sql: str, params: Optional[Iterable[Any]] = None) -> int:
    """
    Ejecuta un INSERT / UPDATE / DELETE.
    Devuelve el lastrowid (para INSERT) o el numero de filas afectadas.
    Hace commit automatico.
    """
    with cursor(commit=True) as cur:
        cur.execute(sql, params or ())
        return cur.lastrowid or cur.rowcount


def test_connection() -> bool:
    """Devuelve True si la BD responde a un SELECT 1."""
    try:
        with cursor(dictionary=False) as cur:
            cur.execute("SELECT 1")
            return cur.fetchone()[0] == 1
    except (DBConfigError, DBConnectionError, MySQLError):
        return False


if __name__ == "__main__":
    # Ejecuta `python -m src.db` para probar la conexion rapido.
    print("Probando conexion a MySQL...")
    if test_connection():
        print("OK: conexion exitosa a la BD 'bazar_monitos'.")
    else:
        print("ERROR: no se pudo conectar. Revisa el archivo .env y que MySQL este corriendo.")
