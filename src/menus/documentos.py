"""
Modulo de documentos tributarios.
HU4 - Como un vendedor, necesito generar una BOLETA, con la finalidad de
      entregar un comprobante de compra al cliente. (Mario Aguirre)
HU5 - Como un vendedor, necesito generar una FACTURA con datos del cliente,
      con la finalidad de emitir un documento tributario valido. (Isaias Baeza)
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from src.db import query_one, execute
from src.menus.registrar_venta import Venta, guardar_venta


# ---------------------------------------------------------------------------
# Datos del emisor (bazar). En un sistema real vendrian de configuracion.
# ---------------------------------------------------------------------------
EMISOR_NOMBRE = "BAZAR LOS MONITOS DE LA NONA"
EMISOR_RUT = "76.543.210-9"
EMISOR_GIRO = "Venta al por menor de articulos varios"
ANCHO = 60


# ---------------------------------------------------------------------------
# Helpers comunes
# ---------------------------------------------------------------------------
def _nombre_vendedor(vendedor_id: int) -> str:
    """Devuelve el nombre del vendedor para la cabecera del documento."""
    fila = query_one(
        "SELECT nombre_completo FROM usuarios WHERE id = %s", (vendedor_id,)
    )
    return fila["nombre_completo"] if fila else f"ID {vendedor_id}"


def _money(valor) -> str:
    return f"${Decimal(valor):,.0f}"


def _linea_detalle(venta: Venta) -> list[str]:
    """Filas de la tabla de productos, comunes a boleta y factura."""
    filas = [
        f"  {'PRODUCTO':<26} {'CANT':>4} {'P.UNIT':>11} {'SUBTOTAL':>13}",
        "  " + "-" * 56,
    ]
    for d in venta.detalles:
        filas.append(
            f"  {d.nombre[:26]:<26} {d.cantidad:>4} "
            f"{_money(d.precio_unitario):>11} {_money(d.subtotal):>13}"
        )
    return filas


def _bloque_totales(totales: dict) -> list[str]:
    """Bloque neto / IVA 19% / total, alineado a la derecha (HU5.4)."""
    return [
        "  " + "-" * 56,
        f"  {'Neto:':>44} {_money(totales['neto']):>12}",
        f"  {'IVA 19%:':>44} {_money(totales['iva']):>12}",
        f"  {'TOTAL:':>44} {_money(totales['total']):>12}",
    ]


# ---------------------------------------------------------------------------
# HU4 - BOLETA (Mario Aguirre)
# ---------------------------------------------------------------------------
def _plantilla_boleta(venta: Venta, folio: str, totales: dict) -> str:
    """HU4.1: plantilla de boleta en texto plano (cabecera + detalle)."""
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
    lineas = [
        "=" * ANCHO,
        EMISOR_NOMBRE.center(ANCHO),
        "BOLETA ELECTRONICA".center(ANCHO),
        f"Folio: {folio}".center(ANCHO),
        "=" * ANCHO,
        f"  Fecha:   {ahora}",
        f"  Vendedor: {_nombre_vendedor(venta.vendedor_id)}",
        f"  Codigo venta: {venta.codigo}",
    ]
    lineas += _linea_detalle(venta)
    lineas += _bloque_totales(totales)
    lineas += [
        "=" * ANCHO,
        "Gracias por su compra".center(ANCHO),
        "=" * ANCHO,
    ]
    return "\n".join(lineas)


def generar_boleta(venta: Venta) -> dict:
    """
    HU4.2: persiste la venta como BOLETA (INSERT) y obtiene un folio unico.
    Devuelve {'folio', 'venta_id', 'codigo', 'neto', 'iva', 'total', 'texto'}.
    """
    res = guardar_venta(venta, "BOLETA")
    folio = f"BOL-{res['venta_id']:06d}"
    totales = {"neto": res["neto"], "iva": res["iva"], "total": res["total"]}
    texto = _plantilla_boleta(venta, folio, totales)
    return {"folio": folio, "texto": texto, **res}


# ---------------------------------------------------------------------------
# HU5 - FACTURA (Isaias Baeza)
# ---------------------------------------------------------------------------
def solicitar_datos_cliente() -> dict | None:
    """
    HU5.2: solicita por consola los datos del cliente para la factura.
    Devuelve un dict con razon_social, rut, giro y direccion, o None si el
    usuario deja vacia la razon social (cancela la factura).
    """
    print("\n  Datos del cliente para la factura")
    print("  (deja vacia la 'Razon social' para cancelar)")
    razon_social = input("  Razon social: ").strip()
    if not razon_social:
        return None
    rut = input("  RUT (ej: 12.345.678-9): ").strip()
    giro = input("  Giro: ").strip()
    direccion = input("  Direccion: ").strip()
    return {
        "razon_social": razon_social,
        "rut": rut,
        "giro": giro,
        "direccion": direccion,
    }


def guardar_cliente(cliente: dict) -> int:
    """
    Persiste el cliente para la factura. Si ya existe uno con el mismo RUT,
    lo reutiliza (la tabla tiene UNIQUE en rut). Devuelve el cliente_id.
    """
    rut = (cliente.get("rut") or "").strip() or None
    if rut:
        existente = query_one("SELECT id FROM clientes WHERE rut = %s", (rut,))
        if existente:
            return existente["id"]
    return execute(
        """
        INSERT INTO clientes (razon_social, rut, giro, direccion)
        VALUES (%s, %s, %s, %s)
        """,
        (
            cliente.get("razon_social", "").strip(),
            rut,
            (cliente.get("giro") or "").strip() or None,
            (cliente.get("direccion") or "").strip() or None,
        ),
    )


def _plantilla_factura(venta: Venta, cliente: dict, folio: str, totales: dict) -> str:
    """HU5.1: plantilla de factura en texto plano (con datos del cliente)."""
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
    lineas = [
        "=" * ANCHO,
        EMISOR_NOMBRE.center(ANCHO),
        "FACTURA ELECTRONICA".center(ANCHO),
        f"Folio: {folio}".center(ANCHO),
        "=" * ANCHO,
        f"  Emisor: {EMISOR_NOMBRE}",
        f"  RUT emisor: {EMISOR_RUT}   Giro: {EMISOR_GIRO}",
        "  " + "-" * 56,
        "  DATOS DEL CLIENTE",
        f"  Razon social: {cliente.get('razon_social', '')}",
        f"  RUT: {cliente.get('rut') or '-'}",
        f"  Giro: {cliente.get('giro') or '-'}",
        f"  Direccion: {cliente.get('direccion') or '-'}",
        "  " + "-" * 56,
        f"  Fecha:   {ahora}",
        f"  Vendedor: {_nombre_vendedor(venta.vendedor_id)}",
        f"  Codigo venta: {venta.codigo}",
    ]
    lineas += _linea_detalle(venta)
    lineas += _bloque_totales(totales)
    lineas += [
        "=" * ANCHO,
        "Documento tributario valido".center(ANCHO),
        "=" * ANCHO,
    ]
    return "\n".join(lineas)


def generar_factura(venta: Venta, cliente: dict) -> dict:
    """
    HU5.3: persiste el cliente y la venta como FACTURA (INSERT) con numero unico.
    Devuelve {'folio', 'cliente_id', 'venta_id', 'codigo', 'neto', 'iva',
              'total', 'texto'}.
    """
    cliente_id = guardar_cliente(cliente)
    res = guardar_venta(venta, "FACTURA", cliente_id)
    folio = f"FAC-{res['venta_id']:06d}"
    totales = {"neto": res["neto"], "iva": res["iva"], "total": res["total"]}
    texto = _plantilla_factura(venta, cliente, folio, totales)
    return {"folio": folio, "cliente_id": cliente_id, "texto": texto, **res}


# ---------------------------------------------------------------------------
# Vista previa (HU4.3 / HU5.5)
# ---------------------------------------------------------------------------
def mostrar_documento(texto: str) -> None:
    """Imprime la vista previa del documento en la terminal."""
    print()
    print(texto)
