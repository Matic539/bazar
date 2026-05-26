"""
Modulo de autenticacion.
HU1 / HU6 / HU12 - Login de los tres roles (Vendedor, Jefe de Ventas, Admin).
Autor: Matias Lopez

Decisiones:
- Login por 'username' (coincide con la columna UNIQUE del esquema).
- Hash de contrasena: SHA-256 (alineado con HU13 de Isaias).
- La consulta JOIN devuelve el rol para que el main.py despache el menu correcto.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Optional

from src.db import query_one


# Nombres de rol tal como estan sembrados en la tabla 'roles'.
ROL_ADMIN = "Administrador"
ROL_JEFE = "Jefe de Ventas"
ROL_VENDEDOR = "Vendedor"


@dataclass(frozen=True)
class Usuario:
    """Representacion ligera del usuario autenticado."""
    id: int
    nombre_completo: str
    username: str
    rol: str           # 'Administrador' | 'Jefe de Ventas' | 'Vendedor'
    rol_id: int

    @property
    def es_admin(self) -> bool:
        return self.rol == ROL_ADMIN

    @property
    def es_jefe(self) -> bool:
        return self.rol == ROL_JEFE

    @property
    def es_vendedor(self) -> bool:
        return self.rol == ROL_VENDEDOR


def hash_password(password: str) -> str:
    """SHA-256 en hex. Compartido con HU13 (gestion de usuarios)."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def autenticar(username: str, password: str) -> Optional[Usuario]:
    """
    Valida credenciales contra la BD.
    Retorna Usuario si las credenciales son correctas y el usuario esta activo;
    None en cualquier otro caso (no se distingue para no filtrar info).

    Excepciones de BD se propagan (las maneja la capa de menus/main).
    """
    if not username or not password:
        return None

    sql = """
        SELECT u.id,
               u.nombre_completo,
               u.username,
               u.password,
               u.estado,
               u.rol_id,
               r.nombre AS rol
        FROM   usuarios u
        JOIN   roles r ON r.id = u.rol_id
        WHERE  u.username = %s
        LIMIT  1
    """
    fila = query_one(sql, (username.strip(),))
    if fila is None:
        return None
    if not fila["estado"]:
        return None
    if fila["password"] != hash_password(password):
        return None

    return Usuario(
        id=fila["id"],
        nombre_completo=fila["nombre_completo"],
        username=fila["username"],
        rol=fila["rol"],
        rol_id=fila["rol_id"],
    )
