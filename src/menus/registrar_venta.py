"""
Modulo de registro de ventas.
HU2 - Como un vendedor, necesito registrar una venta agregando productos,
      con la finalidad de generar un documento de venta. (Isaias Baeza)
HU3 - Como un vendedor, necesito buscar productos por codigo o nombre,
      con la finalidad de agregarlos rapidamente a la venta. (Mario Aguirre)
"""
from __future__ import annotations

import uuid
from decimal import Decimal, ROUND_HALF_UP

from src.auth import Usuario
from src.db import (
    DBConfigError,
    DBConnectionError,
    cursor,
    query_all,
    query_one,
)
from src.menus.comun import encabezado, leer_opcion, limpiar, pausar


IVA_TASA = Decimal("0.19")
DOC_POR_DEFECTO = "BOLETA"


# ---------------------------------------------------------------------------
# Modelo en memoria
# ---------------------------------------------------------------------------
class DetalleVenta:
    """Una linea de la venta (un producto con su cantidad)."""

    def __init__(self, producto_id: int, sku: str, nombre: str, cantidad: int, precio):
        self.producto_id = producto_id
        self.sku = sku
        self.nombre = nombre
        self.cantidad = int(cantidad)
        self.precio_unitario = Decimal(str(precio))

    @property
    def subtotal(self) -> Decimal:
        return self.precio_unitario * self.cantidad


class Venta:
    """Venta en construccion (carrito) antes de persistirla."""

    def __init__(self, vendedor_id: int, jornada_id: int):
        self.codigo = f"VT-{uuid.uuid4().hex[:8].upper()}"
        self.vendedor_id = vendedor_id
        self.jornada_id = jornada_id
        self.detalles: list[DetalleVenta] = []

    def agregar_detalle(self, producto: dict, cantidad: int) -> None:
        """Agrega un producto; si ya esta en el carrito, suma la cantidad."""
        if cantidad <= 0:
            raise ValueError("La cantidad debe ser mayor que cero.")
        for d in self.detalles:
            if d.producto_id == producto["id"]:
                d.cantidad += cantidad
                return
        self.detalles.append(
            DetalleVenta(
                producto["id"],
                producto.get("sku", ""),
                producto["nombre"],
                cantidad,
                producto["precio"],
            )
        )

    def calcular_totales(self) -> dict:
        """Devuelve neto, iva y total (Decimal con 2 decimales)."""
        neto = sum((d.subtotal for d in self.detalles), Decimal("0"))
        neto = neto.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        iva = (neto * IVA_TASA).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total = neto + iva
        return {"neto": neto, "iva": iva, "total": total}

    @property
    def vacia(self) -> bool:
        return not self.detalles


# ---------------------------------------------------------------------------
# HU3 - Busqueda de productos
# ---------------------------------------------------------------------------
def buscar_productos(termino: str) -> list[dict]:
    """
    Busca productos activos por SKU exacto o por nombre (LIKE).
    Capa de datos pura (sin input/print) para poder probarla.
    """
    termino = (termino or "").strip()
    if not termino:
        return []
    return query_all(
        """
        SELECT id, sku, nombre, precio
        FROM   productos
        WHERE  activo = TRUE
          AND (sku = %s OR nombre LIKE %s)
        ORDER BY nombre
        LIMIT 20
        """,
        (termino, f"%{termino}%"),
    )


def _leer_entero(prompt: str, minimo: int = 1) -> int | None:
    """Lee un entero >= minimo; None si el usuario cancela con vacio."""
    valor = input(prompt).strip()
    if valor == "":
        return None
    if not valor.lstrip("-").isdigit():
        print("  Debe ingresar un numero entero.")
        return _leer_entero(prompt, minimo)
    n = int(valor)
    if n < minimo:
        print(f"  El valor debe ser mayor o igual a {minimo}.")
        return _leer_entero(prompt, minimo)
    return n


def buscar_producto_para_venta() -> dict | None:
    """HU3: busca, muestra resultados tabulados y permite seleccionar uno."""
    termino = input("\n  Ingrese SKU o nombre: ").strip()
    try:
        productos = buscar_productos(termino)
    except (DBConfigError, DBConnectionError) as e:
        print(f"\n  ERROR de BD: {e}")
        pausar()
        return None

    if not productos:
        print("  No se encontraron productos para ese criterio.")
        pausar()
        return None

    print()
    print(f"  {'N':<3} {'SKU':<14} {'NOMBRE':<28} {'PRECIO':>10}")
    print("  " + "-" * 58)
    for i, p in enumerate(productos, 1):
        print(f"  {i:<3} {p['sku'][:14]:<14} {p['nombre'][:28]:<28} ${Decimal(p['precio']):>9,.0f}")

    op = _leer_entero("\n  Seleccione N (0 para cancelar): ", minimo=0)
    if not op or op == 0 or op > len(productos):
        return None
    return productos[op - 1]


# ---------------------------------------------------------------------------
# HU2 - Registro de venta
# ---------------------------------------------------------------------------
def obtener_jornada_abierta() -> dict | None:
    """Devuelve la jornada ABIERTA (la mas reciente) o None."""
    return query_one(
        "SELECT id, fecha FROM jornadas WHERE estado = 'ABIERTO' ORDER BY fecha DESC LIMIT 1"
    )


def _id_tipo_documento(nombre: str) -> int:
    fila = query_one("SELECT id FROM tipos_documento WHERE nombre = %s", (nombre,))
    if not fila:
        raise ValueError(f"No existe el tipo de documento '{nombre}'.")
    return fila["id"]


def guardar_venta(
    venta: Venta,
    tipo_documento: str = DOC_POR_DEFECTO,
    cliente_id: int | None = None,
) -> dict:
    """
    Persiste la venta en una transaccion: cabecera + detalle.
    Devuelve {'venta_id', 'codigo', 'neto', 'iva', 'total'}.
    Lanza ValueError si el carrito esta vacio.

    'cliente_id' se usa para las facturas (HU5); las boletas lo dejan en NULL.
    """
    if venta.vacia:
        raise ValueError("No se puede guardar una venta sin productos.")

    totales = venta.calcular_totales()
    tipo_doc_id = _id_tipo_documento(tipo_documento)

    # Una sola conexion/transaccion: si algo falla, rollback automatico.
    with cursor(commit=True) as cur:
        cur.execute(
            """
            INSERT INTO ventas
                (codigo_venta, vendedor_id, jornada_id, tipo_documento_id,
                 cliente_id, total_neto, iva, total)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                venta.codigo,
                venta.vendedor_id,
                venta.jornada_id,
                tipo_doc_id,
                cliente_id,
                totales["neto"],
                totales["iva"],
                totales["total"],
            ),
        )
        venta_id = cur.lastrowid
        for d in venta.detalles:
            cur.execute(
                """
                INSERT INTO detalle_venta (venta_id, producto_id, cantidad, precio_unitario)
                VALUES (%s, %s, %s, %s)
                """,
                (venta_id, d.producto_id, d.cantidad, d.precio_unitario),
            )

    return {
        "venta_id": venta_id,
        "codigo": venta.codigo,
        "neto": totales["neto"],
        "iva": totales["iva"],
        "total": totales["total"],
    }


def _mostrar_carrito(venta: Venta) -> None:
    if venta.vacia:
        print("\n  (Carrito vacio)")
        return
    print()
    print(f"  {'PRODUCTO':<28} {'CANT':>5} {'P.UNIT':>10} {'SUBTOTAL':>12}")
    print("  " + "-" * 58)
    for d in venta.detalles:
        print(
            f"  {d.nombre[:28]:<28} {d.cantidad:>5} "
            f"${Decimal(d.precio_unitario):>9,.0f} ${Decimal(d.subtotal):>11,.0f}"
        )
    t = venta.calcular_totales()
    print("  " + "-" * 58)
    print(f"  {'Neto:':>46} ${t['neto']:>11,.0f}")
    print(f"  {'IVA 19%:':>46} ${t['iva']:>11,.0f}")
    print(f"  {'TOTAL:':>46} ${t['total']:>11,.0f}")


def iniciar_venta(usuario: Usuario, tipo_forzado: str | None = None) -> None:
    """
    HU2: flujo principal de registro de venta para el vendedor.

    Al finalizar emite el documento tributario (HU4 boleta / HU5 factura).
    Si 'tipo_forzado' viene dado ('BOLETA' o 'FACTURA'), no se pregunta el
    tipo (lo usan las opciones 'Generar boleta/factura' del menu vendedor).
    """
    try:
        jornada = obtener_jornada_abierta()
    except (DBConfigError, DBConnectionError) as e:
        print(f"\n  ERROR de BD: {e}")
        pausar()
        return

    if not jornada:
        print("\n  No hay una jornada abierta. Pide al Jefe de Ventas que abra el dia.")
        pausar()
        return

    carrito = Venta(usuario.id, jornada["id"])

    while True:
        limpiar()
        titulo = "NUEVA VENTA"
        if tipo_forzado:
            titulo += f" ({tipo_forzado})"
        encabezado(titulo, f"Vendedor: {usuario.nombre_completo}")
        _mostrar_carrito(carrito)
        print("-" * 60)
        print("  1. Buscar y agregar producto")
        print("  2. Finalizar y emitir documento")
        print("  0. Cancelar venta")
        print("-" * 60)

        op = leer_opcion({"0", "1", "2"})
        if op == "1":
            producto = buscar_producto_para_venta()
            if producto:
                cant = _leer_entero("  Cantidad: ", minimo=1)
                if cant:
                    carrito.agregar_detalle(producto, cant)
        elif op == "2":
            if carrito.vacia:
                print("\n  No puedes guardar una venta sin productos.")
                pausar()
                continue
            if _finalizar_venta(carrito, tipo_forzado):
                return
        elif op == "0":
            print("\n  Venta cancelada.")
            pausar()
            return


def _finalizar_venta(carrito: Venta, tipo_forzado: str | None) -> bool:
    """
    Cierra la venta emitiendo boleta o factura y muestra la vista previa.
    Devuelve True si se debe salir del flujo de venta (emitida o cancelada
    de forma definitiva), False si se debe permanecer en el carrito.
    Import local de 'documentos' para evitar import circular.
    """
    from src.menus.documentos import (
        generar_boleta,
        generar_factura,
        mostrar_documento,
        solicitar_datos_cliente,
    )

    tipo = tipo_forzado
    if tipo is None:
        print("\n  Tipo de documento a emitir:")
        print("    1. Boleta")
        print("    2. Factura")
        tipo = "BOLETA" if leer_opcion({"1", "2"}) == "1" else "FACTURA"

    try:
        if tipo == "FACTURA":
            cliente = solicitar_datos_cliente()
            if cliente is None:
                print("\n  Factura cancelada: faltan datos del cliente.")
                pausar()
                return False
            doc = generar_factura(carrito, cliente)
        else:
            doc = generar_boleta(carrito)
        mostrar_documento(doc["texto"])
        print(f"\n  OK: {tipo} {doc['folio']} emitida (venta id {doc['venta_id']}).")
    except (DBConfigError, DBConnectionError) as e:
        print(f"\n  ERROR de BD: {e}")
    except Exception as e:
        print(f"\n  ERROR al emitir el documento: {e}")
    pausar()
    return True
