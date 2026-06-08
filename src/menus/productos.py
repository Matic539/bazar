"""
Modulo de Gestion de Productos (Catalogo).
HU7 - Como un jefe de ventas, necesito agregar productos al sistema,
    con la finalidad de que esten disponibles para la venta.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

from mysql.connector import Error as MySQLError

from src.auth import Usuario, ROL_JEFE
from src.db import DBConfigError, DBConnectionError, execute, query_all, query_one
from src.menus.comun import encabezado, leer_opcion, limpiar, pausar


# ---------------------------------------------------------------------------
# Excepciones del modulo
# ---------------------------------------------------------------------------
class ProductoError(Exception):
    """Error de validacion o de negocio en la gestion de productos."""


class PermisoDenegado(Exception):
    """Se levanta cuando un rol distinto de Jefe intenta gestionar productos."""


def asegurar_jefe(usuario: Usuario) -> None:
    """HU7 - Restringir el modulo al rol Jefe de Ventas."""
    if not usuario.es_jefe:
        raise PermisoDenegado(
            f"Acceso denegado: el rol '{usuario.rol}' no puede gestionar productos."
        )


# ---------------------------------------------------------------------------
# Validaciones de entrada
# ---------------------------------------------------------------------------
SKU_MAX = 50
NOMBRE_MAX = 150
DESC_MAX = 255
PRECIO_MAX = Decimal("9999999999.99")


def _validar_sku(sku: str) -> str:
    sku = (sku or "").strip()
    if not sku:
        raise ProductoError("El SKU no puede estar vacio.")
    if len(sku) > SKU_MAX:
        raise ProductoError(f"El SKU no puede superar {SKU_MAX} caracteres.")
    return sku


def _validar_nombre(nombre: str) -> str:
    nombre = (nombre or "").strip()
    if not nombre:
        raise ProductoError("El nombre no puede estar vacio.")
    if len(nombre) > NOMBRE_MAX:
        raise ProductoError(f"El nombre no puede superar {NOMBRE_MAX} caracteres.")
    return nombre


def _validar_descripcion(desc: Optional[str]) -> Optional[str]:
    if desc is None:
        return None
    desc = desc.strip()
    if not desc:
        return None
    if len(desc) > DESC_MAX:
        raise ProductoError(f"La descripcion no puede superar {DESC_MAX} caracteres.")
    return desc


def _validar_precio(precio) -> Decimal:
    """Acepta str / int / float / Decimal. Devuelve Decimal con 2 decimales."""
    try:
        valor = Decimal(str(precio).strip().replace(",", "."))
    except (InvalidOperation, AttributeError):
        raise ProductoError("El precio debe ser un numero valido.")
    if valor < 0:
        raise ProductoError("El precio no puede ser negativo.")
    if valor > PRECIO_MAX:
        raise ProductoError("El precio excede el maximo permitido.")
    return valor.quantize(Decimal("0.01"))


# ---------------------------------------------------------------------------
# Capa de datos: categorias
# ---------------------------------------------------------------------------
def listar_categorias() -> list[dict]:
    """Devuelve todas las categorias ordenadas por nombre."""
    return query_all("SELECT id, nombre FROM categorias_producto ORDER BY nombre")


def obtener_o_crear_categoria(nombre: str) -> int:
    """
    Devuelve el id de la categoria con ese nombre; si no existe, la crea.
    HU7 (decision de equipo): se permite crear categoria nueva al vuelo.
    """
    nombre = (nombre or "").strip()
    if not nombre:
        raise ProductoError("El nombre de la categoria no puede estar vacio.")
    if len(nombre) > 100:
        raise ProductoError("El nombre de la categoria no puede superar 100 caracteres.")

    fila = query_one(
        "SELECT id FROM categorias_producto WHERE nombre = %s", (nombre,)
    )
    if fila:
        return fila["id"]
    return execute(
        "INSERT INTO categorias_producto (nombre) VALUES (%s)", (nombre,)
    )


# ---------------------------------------------------------------------------
# Capa de datos: productos
# ---------------------------------------------------------------------------
def obtener_producto(producto_id: int) -> Optional[dict]:
    return query_one(
        """
        SELECT p.id, p.sku, p.nombre, p.descripcion, p.precio,
               p.categoria_id, p.activo, c.nombre AS categoria
        FROM   productos p
        LEFT JOIN categorias_producto c ON c.id = p.categoria_id
        WHERE  p.id = %s
        """,
        (producto_id,),
    )


def obtener_producto_por_sku(sku: str) -> Optional[dict]:
    return query_one(
        "SELECT id, sku, nombre, precio, activo FROM productos WHERE sku = %s",
        (sku,),
    )


def contar_productos(
    filtro_sku: Optional[str] = None,
    filtro_nombre: Optional[str] = None,
    incluir_inactivos: bool = False,
) -> int:
    """Total de productos que cumplen los filtros (para la paginacion)."""
    where, params = _construir_where(filtro_sku, filtro_nombre, incluir_inactivos)
    fila = query_one(f"SELECT COUNT(*) AS total FROM productos p {where}", params)
    return int(fila["total"]) if fila else 0


def _construir_where(filtro_sku, filtro_nombre, incluir_inactivos):
    """Arma la clausula WHERE parametrizada compartida por listar/contar."""
    condiciones = []
    params: list = []
    if not incluir_inactivos:
        condiciones.append("p.activo = TRUE")
    if filtro_sku:
        condiciones.append("p.sku = %s")
        params.append(filtro_sku.strip())
    if filtro_nombre:
        condiciones.append("p.nombre LIKE %s")
        params.append(f"%{filtro_nombre.strip()}%")
    where = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
    return where, tuple(params)


def listar_productos(
    filtro_sku: Optional[str] = None,
    filtro_nombre: Optional[str] = None,
    pagina: int = 1,
    por_pagina: int = 10,
    incluir_inactivos: bool = False,
) -> list[dict]:
    """
    SELECT de productos con filtros (sku exacto, nombre LIKE) y paginacion.
    'pagina' empieza en 1.
    """
    pagina = max(1, int(pagina))
    por_pagina = max(1, int(por_pagina))
    offset = (pagina - 1) * por_pagina

    where, params = _construir_where(filtro_sku, filtro_nombre, incluir_inactivos)
    sql = f"""
        SELECT p.id, p.sku, p.nombre, p.descripcion, p.precio,
               p.categoria_id, p.activo, c.nombre AS categoria
        FROM   productos p
        LEFT JOIN categorias_producto c ON c.id = p.categoria_id
        {where}
        ORDER BY p.nombre
        LIMIT %s OFFSET %s
    """
    return query_all(sql, params + (por_pagina, offset))


def agregar_producto(
    sku: str,
    nombre: str,
    precio,
    descripcion: Optional[str] = None,
    categoria_id: Optional[int] = None,
) -> int:
    """
    INSERT de un producto nuevo. Valida entradas y unicidad del SKU.
    Devuelve el id del producto creado. Lanza ProductoError si el SKU ya existe.
    """
    sku = _validar_sku(sku)
    nombre = _validar_nombre(nombre)
    precio = _validar_precio(precio)
    descripcion = _validar_descripcion(descripcion)

    if obtener_producto_por_sku(sku):
        raise ProductoError(f"Ya existe un producto con el SKU '{sku}'.")

    try:
        return execute(
            """
            INSERT INTO productos (sku, nombre, descripcion, precio, categoria_id)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (sku, nombre, descripcion, precio, categoria_id),
        )
    except MySQLError as e:
        # 1062 = entrada duplicada (carrera contra el chequeo previo).
        if getattr(e, "errno", None) == 1062:
            raise ProductoError(f"Ya existe un producto con el SKU '{sku}'.") from e
        raise


def editar_producto(producto_id: int, **campos) -> int:
    """
    UPDATE parcial de un producto. Campos aceptados:
    sku, nombre, precio, descripcion, categoria_id, activo.
    Devuelve el numero de filas afectadas. Lanza ProductoError si no existe
    o si el nuevo SKU choca con otro producto.
    """
    actual = obtener_producto(producto_id)
    if not actual:
        raise ProductoError(f"No existe un producto con id {producto_id}.")

    set_parts: list[str] = []
    params: list = []

    if "sku" in campos:
        nuevo_sku = _validar_sku(campos["sku"])
        otro = obtener_producto_por_sku(nuevo_sku)
        if otro and otro["id"] != producto_id:
            raise ProductoError(f"Ya existe otro producto con el SKU '{nuevo_sku}'.")
        set_parts.append("sku = %s")
        params.append(nuevo_sku)
    if "nombre" in campos:
        set_parts.append("nombre = %s")
        params.append(_validar_nombre(campos["nombre"]))
    if "precio" in campos:
        set_parts.append("precio = %s")
        params.append(_validar_precio(campos["precio"]))
    if "descripcion" in campos:
        set_parts.append("descripcion = %s")
        params.append(_validar_descripcion(campos["descripcion"]))
    if "categoria_id" in campos:
        set_parts.append("categoria_id = %s")
        params.append(campos["categoria_id"])
    if "activo" in campos:
        set_parts.append("activo = %s")
        params.append(bool(campos["activo"]))

    if not set_parts:
        raise ProductoError("No se indico ningun campo para actualizar.")

    params.append(producto_id)
    try:
        return execute(
            f"UPDATE productos SET {', '.join(set_parts)} WHERE id = %s",
            tuple(params),
        )
    except MySQLError as e:
        if getattr(e, "errno", None) == 1062:
            raise ProductoError("El SKU indicado ya pertenece a otro producto.") from e
        raise


def cambiar_estado_producto(producto_id: int, activo: bool) -> int:
    """Baja logica: activa (True) o desactiva (False) un producto."""
    if not obtener_producto(producto_id):
        raise ProductoError(f"No existe un producto con id {producto_id}.")
    return execute(
        "UPDATE productos SET activo = %s WHERE id = %s",
        (bool(activo), producto_id),
    )


# ---------------------------------------------------------------------------
# Capa de consola (UI)
# ---------------------------------------------------------------------------
def _fmt_precio(precio) -> str:
    return f"${Decimal(precio):,.0f}"


def _imprimir_tabla(productos: list[dict]) -> None:
    if not productos:
        print("\n  (Sin productos para mostrar)")
        return
    print()
    print(f"  {'ID':<4} {'SKU':<14} {'NOMBRE':<28} {'PRECIO':>12} {'CAT.':<12} {'EST.':<6}")
    print("  " + "-" * 80)
    for p in productos:
        estado = "Activo" if p["activo"] else "Inactivo"
        cat = (p.get("categoria") or "-")[:12]
        print(
            f"  {p['id']:<4} {p['sku'][:14]:<14} {p['nombre'][:28]:<28} "
            f"{_fmt_precio(p['precio']):>12} {cat:<12} {estado:<6}"
        )


def _pedir(texto: str, permitir_vacio: bool = False) -> Optional[str]:
    valor = input(texto).strip()
    if not valor and not permitir_vacio:
        return None
    return valor


def _elegir_categoria() -> Optional[int]:
    """Muestra las categorias y permite elegir una existente o crear una nueva."""
    cats = listar_categorias()
    print("\n  Categorias disponibles:")
    for c in cats:
        print(f"    {c['id']}. {c['nombre']}")
    print("    N. Crear nueva categoria")
    print("    (Enter para dejar sin categoria)")

    ids_validos = {str(c["id"]) for c in cats}
    while True:
        op = input("  Categoria: ").strip()
        if op == "":
            return None
        if op.upper() == "N":
            nombre = _pedir("  Nombre de la nueva categoria: ")
            if not nombre:
                print("  Nombre invalido.")
                continue
            try:
                return obtener_o_crear_categoria(nombre)
            except ProductoError as e:
                print(f"  {e}")
                continue
        if op in ids_validos:
            return int(op)
        print("  Opcion invalida.")


def _flujo_agregar(usuario: Usuario) -> None:
    limpiar()
    encabezado("Gestion de Productos", "Agregar producto")
    try:
        sku = _pedir("  SKU (LCH-SOP-ENT-1L (Leche Soprole Entera 1 Litro)): ")
        nombre = _pedir("  Nombre: ")
        precio = _pedir("  Precio: ")
        descripcion = _pedir("  Descripcion (opcional): ", permitir_vacio=True)
        categoria_id = _elegir_categoria()

        nuevo_id = agregar_producto(sku, nombre, precio, descripcion, categoria_id)
        print(f"\n  OK: Producto agregado con id {nuevo_id}.")
    except ProductoError as e:
        print(f"\n  ERROR de validacion: {e}")
    except (DBConfigError, DBConnectionError) as e:
        print(f"\n  ERROR de BD: {e}")
    except MySQLError as e:
        print(f"\n  ERROR SQL: {e}")
    pausar()


def _flujo_listar(usuario: Usuario) -> None:
    pagina = 1
    por_pagina = 10
    filtro_sku = None
    filtro_nombre = None
    incluir_inactivos = False

    while True:
        limpiar()
        encabezado("Gestion de Productos", "Listado / Busqueda")
        filtros = []
        if filtro_sku:
            filtros.append(f"sku={filtro_sku}")
        if filtro_nombre:
            filtros.append(f"nombre~{filtro_nombre}")
        if incluir_inactivos:
            filtros.append("incluye inactivos")
        print(f"  Filtros: {', '.join(filtros) if filtros else '(ninguno)'}")

        try:
            total = contar_productos(filtro_sku, filtro_nombre, incluir_inactivos)
            total_paginas = max(1, (total + por_pagina - 1) // por_pagina)
            pagina = min(pagina, total_paginas)
            productos = listar_productos(
                filtro_sku, filtro_nombre, pagina, por_pagina, incluir_inactivos
            )
            _imprimir_tabla(productos)
            print(f"\n  Pagina {pagina}/{total_paginas}  -  {total} producto(s)")
        except (DBConfigError, DBConnectionError) as e:
            print(f"\n  ERROR de BD: {e}")
            pausar()
            return
        except MySQLError as e:
            print(f"\n  ERROR SQL: {e}")
            pausar()
            return

        print("-" * 60)
        print("  S. Filtrar por SKU    N. Filtrar por nombre    L. Limpiar filtros")
        print("  I. Incluir/ocultar inactivos")
        print("  A. Pagina anterior    D. Pagina siguiente")
        print("  0. Volver")
        op = input("  Opcion: ").strip().upper()

        if op == "S":
            filtro_sku = _pedir("  SKU exacto: ", permitir_vacio=True) or None
            pagina = 1
        elif op == "N":
            filtro_nombre = _pedir("  Nombre contiene: ", permitir_vacio=True) or None
            pagina = 1
        elif op == "L":
            filtro_sku = filtro_nombre = None
            pagina = 1
        elif op == "I":
            incluir_inactivos = not incluir_inactivos
            pagina = 1
        elif op == "A":
            pagina = max(1, pagina - 1)
        elif op == "D":
            pagina = min(total_paginas, pagina + 1)
        elif op == "0":
            return


def _flujo_editar(usuario: Usuario) -> None:
    limpiar()
    encabezado("Gestion de Productos", "Editar producto")
    try:
        raw_id = _pedir("  ID del producto a editar: ")
        if not raw_id or not raw_id.isdigit():
            print("\n  ERROR: ID invalido.")
            pausar()
            return
        producto = obtener_producto(int(raw_id))
        if not producto:
            print("\n  ERROR: No existe un producto con ese id.")
            pausar()
            return

        print(f"\n  Editando: [{producto['sku']}] {producto['nombre']}")
        print("  Deja en blanco cualquier campo que no quieras cambiar.\n")

        campos: dict = {}
        nuevo_sku = _pedir(f"  SKU [{producto['sku']}]: ", permitir_vacio=True)
        if nuevo_sku:
            campos["sku"] = nuevo_sku
        nuevo_nombre = _pedir(f"  Nombre [{producto['nombre']}]: ", permitir_vacio=True)
        if nuevo_nombre:
            campos["nombre"] = nuevo_nombre
        nuevo_precio = _pedir(f"  Precio [{producto['precio']}]: ", permitir_vacio=True)
        if nuevo_precio:
            campos["precio"] = nuevo_precio
        nueva_desc = _pedir(
            f"  Descripcion [{producto.get('descripcion') or ''}]: ", permitir_vacio=True
        )
        if nueva_desc:
            campos["descripcion"] = nueva_desc

        if input("  Cambiar categoria? (s/N): ").strip().lower() == "s":
            campos["categoria_id"] = _elegir_categoria()

        if not campos:
            print("\n  No se realizaron cambios.")
            pausar()
            return

        afectadas = editar_producto(producto["id"], **campos)
        print(f"\n  OK: Producto actualizado ({afectadas} fila/s).")
    except ProductoError as e:
        print(f"\n  ERROR de validacion: {e}")
    except (DBConfigError, DBConnectionError) as e:
        print(f"\n  ERROR de BD: {e}")
    except MySQLError as e:
        print(f"\n  ERROR SQL: {e}")
    pausar()


def _flujo_baja(usuario: Usuario) -> None:
    limpiar()
    encabezado("Gestion de Productos", "Activar / Desactivar producto")
    try:
        raw_id = _pedir("  ID del producto: ")
        if not raw_id or not raw_id.isdigit():
            print("\n  ERROR: ID invalido.")
            pausar()
            return
        producto = obtener_producto(int(raw_id))
        if not producto:
            print("\n  ERROR: No existe un producto con ese id.")
            pausar()
            return

        estado_actual = "Activo" if producto["activo"] else "Inactivo"
        print(f"\n  [{producto['sku']}] {producto['nombre']} - Estado: {estado_actual}")
        nuevo_estado = not producto["activo"]
        accion = "ACTIVAR" if nuevo_estado else "DESACTIVAR"
        if input(f"  Confirmar {accion}? (s/N): ").strip().lower() != "s":
            print("\n  Operacion cancelada.")
            pausar()
            return

        cambiar_estado_producto(producto["id"], nuevo_estado)
        print(f"\n  OK: Producto {'activado' if nuevo_estado else 'desactivado'}.")
    except ProductoError as e:
        print(f"\n  ERROR de validacion: {e}")
    except (DBConfigError, DBConnectionError) as e:
        print(f"\n  ERROR de BD: {e}")
    except MySQLError as e:
        print(f"\n  ERROR SQL: {e}")
    pausar()


def menu_productos(usuario: Usuario) -> None:
    """Submenu de gestion de productos (catalogo). Solo para Jefe de Ventas."""
    asegurar_jefe(usuario)

    while True:
        limpiar()
        encabezado(
            "BAZAR LOS MONITOS - Gestion de Productos",
            f"Responsable: {usuario.nombre_completo}",
        )
        print("  1. Agregar producto")
        print("  2. Listar / Buscar productos")
        print("  3. Editar producto")
        print("  4. Activar / Desactivar producto")
        print("  0. Volver al menu del Jefe")
        print("-" * 60)

        op = leer_opcion({"1", "2", "3", "4", "0"})
        if op == "1":
            _flujo_agregar(usuario)
        elif op == "2":
            _flujo_listar(usuario)
        elif op == "3":
            _flujo_editar(usuario)
        elif op == "4":
            _flujo_baja(usuario)
        elif op == "0":
            return
