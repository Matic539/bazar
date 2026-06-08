"""
Pruebas CRUD de productos contra la BD.
HU7 - Tarea: Pruebas CRUD de productos contra la BD.
Autor: Matias Lopez

REQUISITOS para correr:
    1. MySQL corriendo con la BD 'bazar_monitos' creada.
    2. .env apuntando a esa BD.
    3. seed de usuarios (para la prueba de restriccion de rol).

Como correr:
    python -m tests.test_productos

Las pruebas crean productos con SKU de prueba ('TST-...') y los borran al
final, dejando la BD como estaba.
"""
from __future__ import annotations

import sys
import traceback
from decimal import Decimal
from typing import Callable

from src.auth import Usuario, ROL_JEFE, ROL_VENDEDOR
from src.db import execute, query_one, test_connection
from src.menus import productos as prod


# ---------- mini framework de aserciones, sin dependencias externas ----------

def _check(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def _run(nombre: str, fn: Callable[[], None]) -> bool:
    try:
        fn()
        print(f"  [OK]   {nombre}")
        return True
    except AssertionError as e:
        print(f"  [FAIL] {nombre}: {e}")
        return False
    except Exception as e:
        print(f"  [ERR]  {nombre}: {type(e).__name__}: {e}")
        traceback.print_exc()
        return False


# ---------- utilidades de apoyo ----------

PREFIJO_TEST = "TST-"


def _usuario_de(username: str, rol: str) -> Usuario:
    fila = query_one(
        "SELECT id, nombre_completo, username, rol_id FROM usuarios WHERE username = %s",
        (username,),
    )
    _check(fila is not None, f"no existe el usuario de prueba '{username}' (corre el seed)")
    return Usuario(
        id=fila["id"],
        nombre_completo=fila["nombre_completo"],
        username=fila["username"],
        rol=rol,
        rol_id=fila["rol_id"],
    )


def _limpiar_productos_test() -> None:
    """Borra todos los productos de prueba (SKU que empieza con 'TST-')."""
    execute("DELETE FROM productos WHERE sku LIKE %s", (PREFIJO_TEST + "%",))


def _limpiar_categoria_test() -> None:
    execute("DELETE FROM categorias_producto WHERE nombre = %s", ("CategoriaTest_ZZ",))


# -------------------------- pruebas: capa de datos --------------------------

def test_agregar_y_obtener_por_sku():
    """agregar_producto inserta y obtener_producto_por_sku lo recupera."""
    sku = PREFIJO_TEST + "A1"
    nuevo_id = prod.agregar_producto(sku, "Producto A", 1990, "desc A")
    _check(nuevo_id > 0, "agregar_producto debe devolver un id valido")

    fila = prod.obtener_producto_por_sku(sku)
    _check(fila is not None, "el producto recien creado debe existir")
    _check(fila["nombre"] == "Producto A", "el nombre debe coincidir")
    _check(Decimal(fila["precio"]) == Decimal("1990.00"), "el precio debe coincidir")


def test_sku_duplicado_rechazado():
    """No se permiten dos productos con el mismo SKU."""
    sku = PREFIJO_TEST + "DUP"
    prod.agregar_producto(sku, "Original", 1000)
    try:
        prod.agregar_producto(sku, "Clon", 2000)
        raise AssertionError("debio lanzar ProductoError por SKU duplicado")
    except prod.ProductoError:
        pass


def test_precio_negativo_rechazado():
    """Un precio negativo debe ser rechazado por la validacion."""
    try:
        prod.agregar_producto(PREFIJO_TEST + "NEG", "Malo", -5)
        raise AssertionError("debio lanzar ProductoError por precio negativo")
    except prod.ProductoError:
        pass


def test_campos_obligatorios():
    """SKU y nombre vacios deben ser rechazados."""
    try:
        prod.agregar_producto("", "Sin sku", 100)
        raise AssertionError("debio rechazar SKU vacio")
    except prod.ProductoError:
        pass
    try:
        prod.agregar_producto(PREFIJO_TEST + "X", "", 100)
        raise AssertionError("debio rechazar nombre vacio")
    except prod.ProductoError:
        pass


def test_listar_con_filtros_y_paginacion():
    """listar_productos filtra por sku/nombre y respeta la paginacion."""
    prod.agregar_producto(PREFIJO_TEST + "L1", "Lapiz Test", 500)
    prod.agregar_producto(PREFIJO_TEST + "L2", "Lapiz Test", 700)
    prod.agregar_producto(PREFIJO_TEST + "L3", "Goma Test", 300)

    # filtro por nombre (LIKE)
    res_nombre = prod.listar_productos(filtro_nombre="Lapiz Test", por_pagina=50)
    _check(len(res_nombre) == 2, f"deben venir 2 'Lapiz Test', vinieron {len(res_nombre)}")

    # filtro por sku exacto
    res_sku = prod.listar_productos(filtro_sku=PREFIJO_TEST + "L3", por_pagina=50)
    _check(len(res_sku) == 1, "el filtro por sku exacto debe traer 1 fila")
    _check(res_sku[0]["nombre"] == "Goma Test", "debe traer el producto correcto")

    # paginacion: 1 por pagina sobre los 2 'Lapiz Test'
    p1 = prod.listar_productos(filtro_nombre="Lapiz Test", pagina=1, por_pagina=1)
    p2 = prod.listar_productos(filtro_nombre="Lapiz Test", pagina=2, por_pagina=1)
    _check(len(p1) == 1 and len(p2) == 1, "cada pagina debe traer 1 fila")
    _check(p1[0]["id"] != p2[0]["id"], "las paginas no deben repetir el mismo producto")

    total = prod.contar_productos(filtro_nombre="Lapiz Test")
    _check(total == 2, f"contar_productos debe devolver 2, devolvio {total}")


def test_editar_producto():
    """editar_producto actualiza solo los campos indicados."""
    pid = prod.agregar_producto(PREFIJO_TEST + "E1", "Antes", 1000)
    afectadas = prod.editar_producto(pid, nombre="Despues", precio=2500)
    _check(afectadas >= 1, "editar_producto debe afectar al menos 1 fila")

    actual = prod.obtener_producto(pid)
    _check(actual["nombre"] == "Despues", "el nombre debe haberse actualizado")
    _check(Decimal(actual["precio"]) == Decimal("2500.00"), "el precio debe haberse actualizado")
    _check(actual["sku"] == PREFIJO_TEST + "E1", "el sku no debia cambiar")


def test_editar_sku_duplicado_rechazado():
    """No se puede editar un producto para dejarle el SKU de otro."""
    prod.agregar_producto(PREFIJO_TEST + "S1", "Uno", 100)
    pid2 = prod.agregar_producto(PREFIJO_TEST + "S2", "Dos", 200)
    try:
        prod.editar_producto(pid2, sku=PREFIJO_TEST + "S1")
        raise AssertionError("debio rechazar el SKU duplicado en edicion")
    except prod.ProductoError:
        pass


def test_baja_logica():
    """cambiar_estado_producto desactiva y el listado lo oculta por defecto."""
    sku = PREFIJO_TEST + "B1"
    pid = prod.agregar_producto(sku, "Baja Logica Test", 999)

    prod.cambiar_estado_producto(pid, False)
    visibles = prod.listar_productos(filtro_sku=sku)
    _check(len(visibles) == 0, "un producto inactivo no debe aparecer por defecto")

    con_inactivos = prod.listar_productos(filtro_sku=sku, incluir_inactivos=True)
    _check(len(con_inactivos) == 1, "debe aparecer al incluir inactivos")
    _check(con_inactivos[0]["activo"] == 0 or con_inactivos[0]["activo"] is False,
           "el producto debe estar marcado como inactivo")

    # reactivar
    prod.cambiar_estado_producto(pid, True)
    _check(len(prod.listar_productos(filtro_sku=sku)) == 1, "reactivado debe volver a verse")


def test_crear_categoria_al_vuelo():
    """obtener_o_crear_categoria crea la categoria si no existe y reutiliza si existe."""
    cid1 = prod.obtener_o_crear_categoria("CategoriaTest_ZZ")
    cid2 = prod.obtener_o_crear_categoria("CategoriaTest_ZZ")
    _check(cid1 == cid2, "la segunda llamada debe reutilizar la misma categoria")

    pid = prod.agregar_producto(PREFIJO_TEST + "C1", "Con Categoria", 100, categoria_id=cid1)
    actual = prod.obtener_producto(pid)
    _check(actual["categoria"] == "CategoriaTest_ZZ", "el producto debe quedar en la categoria")


def test_vendedor_no_puede_gestionar():
    """Restriccion de rol: un vendedor no debe pasar el guard de productos."""
    vende = _usuario_de("vende", ROL_VENDEDOR)
    try:
        prod.asegurar_jefe(vende)
        raise AssertionError("un vendedor NO debe poder gestionar productos")
    except prod.PermisoDenegado:
        pass


# ---------------------- runner ----------------------

PRUEBAS = [
    ("agregar producto y obtener por SKU",       test_agregar_y_obtener_por_sku),
    ("SKU duplicado es rechazado",               test_sku_duplicado_rechazado),
    ("precio negativo es rechazado",             test_precio_negativo_rechazado),
    ("SKU y nombre obligatorios",                test_campos_obligatorios),
    ("listar con filtros y paginacion",          test_listar_con_filtros_y_paginacion),
    ("editar producto (campos parciales)",       test_editar_producto),
    ("editar a SKU duplicado es rechazado",      test_editar_sku_duplicado_rechazado),
    ("baja logica activar/desactivar",           test_baja_logica),
    ("crear categoria al vuelo",                 test_crear_categoria_al_vuelo),
    ("vendedor no puede gestionar productos",    test_vendedor_no_puede_gestionar),
]


def main() -> int:
    print("=" * 60)
    print("  Pruebas CRUD - HU7 gestion de productos")
    print("=" * 60)

    if not test_connection():
        print("\n  No hay conexion con la BD. Aborto.")
        print("  Verifica .env y que MySQL este corriendo.")
        return 1

    # Silenciar pausar() por si alguna prueba toca la capa de consola.
    prod.pausar = lambda *a, **k: None

    ok = 0
    try:
        _limpiar_productos_test()
        for nombre, fn in PRUEBAS:
            if _run(nombre, fn):
                ok += 1
    finally:
        # Dejar la BD limpia pase lo que pase.
        _limpiar_productos_test()
        _limpiar_categoria_test()

    total = len(PRUEBAS)
    print("-" * 60)
    print(f"  Resultado: {ok}/{total} pruebas pasaron")
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
