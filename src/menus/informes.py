"""
Modulo de informes de ventas.
HU10 - Como un jefe de ventas, necesito ver el informe de ventas del dia,
       con la finalidad de analizar el rendimiento de las ventas. (Mario Aguirre)
HU11 - Como un jefe de ventas, necesito filtrar informes por vendedor,
       con la finalidad de analizar el desempeno individual. (Matias Lopez)

Diseño:
- Capa de datos pura (sin input/print) para poder probarla contra la BD.
- Capa de consola que formatea los informes en tablas de texto.
- Solo se consideran ventas en estado 'EMITIDA'.
"""
from __future__ import annotations

from decimal import Decimal

from src.auth import Usuario
from src.db import DBConfigError, DBConnectionError, query_all, query_one
from src.menus.comun import encabezado, leer_opcion, limpiar, pausar


# ---------------------------------------------------------------------------
# HU10 - Capa de datos: informe diario
# ---------------------------------------------------------------------------
def listar_jornadas(limite: int = 30) -> list[dict]:
    """Jornadas mas recientes (con o sin ventas) para elegir el dia a informar."""
    return query_all(
        """
        SELECT j.id,
               j.fecha,
               j.estado,
               COUNT(v.id)                AS n_ventas,
               COALESCE(SUM(v.total), 0)  AS total
        FROM   jornadas j
        LEFT JOIN ventas v
               ON v.jornada_id = j.id AND v.estado = 'EMITIDA'
        GROUP BY j.id, j.fecha, j.estado
        ORDER BY j.fecha DESC
        LIMIT %s
        """,
        (limite,),
    )


def informe_diario(jornada_id: int) -> dict:
    """
    HU10: informe completo de la jornada indicada.

    Devuelve un dict con:
      - 'resumen'       : {n_ventas, neto, iva, total}
      - 'por_documento' : lista {documento, n_ventas, neto, iva, total}
      - 'facturas'      : detalle por factura {venta_id, codigo, cliente,
                          vendedor, neto, iva, total}
      - 'por_vendedor'  : lista {vendedor_id, vendedor, n_ventas, total}
                          ordenada de mayor a menor (el primero es el
                          "vendedor del dia").
    """
    resumen = query_one(
        """
        SELECT COUNT(*)                     AS n_ventas,
               COALESCE(SUM(total_neto), 0) AS neto,
               COALESCE(SUM(iva), 0)        AS iva,
               COALESCE(SUM(total), 0)      AS total
        FROM   ventas
        WHERE  jornada_id = %s AND estado = 'EMITIDA'
        """,
        (jornada_id,),
    ) or {"n_ventas": 0, "neto": 0, "iva": 0, "total": 0}

    # Totales neto / IVA / total por tipo de documento (boleta vs factura).
    por_documento = query_all(
        """
        SELECT td.nombre                      AS documento,
               COUNT(*)                       AS n_ventas,
               COALESCE(SUM(v.total_neto), 0) AS neto,
               COALESCE(SUM(v.iva), 0)        AS iva,
               COALESCE(SUM(v.total), 0)      AS total
        FROM   ventas v
        JOIN   tipos_documento td ON td.id = v.tipo_documento_id
        WHERE  v.jornada_id = %s AND v.estado = 'EMITIDA'
        GROUP BY td.nombre
        ORDER BY total DESC
        """,
        (jornada_id,),
    )

    # Detalle por factura, con cliente y vendedor.
    facturas = query_all(
        """
        SELECT v.id                            AS venta_id,
               v.codigo_venta                  AS codigo,
               COALESCE(c.razon_social, '-')   AS cliente,
               u.nombre_completo               AS vendedor,
               v.total_neto                    AS neto,
               v.iva                           AS iva,
               v.total                         AS total
        FROM   ventas v
        JOIN   tipos_documento td ON td.id = v.tipo_documento_id
        JOIN   usuarios u         ON u.id  = v.vendedor_id
        LEFT JOIN clientes c      ON c.id  = v.cliente_id
        WHERE  v.jornada_id = %s
          AND  v.estado = 'EMITIDA'
          AND  td.nombre = 'FACTURA'
        ORDER BY v.id
        """,
        (jornada_id,),
    )

    # Ranking de vendedores; el primero es el vendedor del dia.
    por_vendedor = query_all(
        """
        SELECT u.id                       AS vendedor_id,
               u.nombre_completo          AS vendedor,
               COUNT(*)                   AS n_ventas,
               COALESCE(SUM(v.total), 0)  AS total
        FROM   ventas v
        JOIN   usuarios u ON u.id = v.vendedor_id
        WHERE  v.jornada_id = %s AND v.estado = 'EMITIDA'
        GROUP BY u.id, u.nombre_completo
        ORDER BY total DESC, n_ventas DESC
        """,
        (jornada_id,),
    )

    return {
        "resumen": resumen,
        "por_documento": por_documento,
        "facturas": facturas,
        "por_vendedor": por_vendedor,
    }


# ---------------------------------------------------------------------------
# HU11 - Capa de datos: informe filtrado por vendedor
# ---------------------------------------------------------------------------
def listar_vendedores_con_ventas() -> list[dict]:
    """Vendedores que registran al menos una venta EMITIDA."""
    return query_all(
        """
        SELECT u.id,
               u.nombre_completo,
               u.username,
               COUNT(v.id)               AS n_ventas,
               COALESCE(SUM(v.total), 0) AS total
        FROM   usuarios u
        JOIN   ventas v ON v.vendedor_id = u.id AND v.estado = 'EMITIDA'
        GROUP BY u.id, u.nombre_completo, u.username
        ORDER BY u.nombre_completo
        """
    )


def dias_con_ventas_de(vendedor_id: int) -> list[dict]:
    """
    HU11: solo los dias (jornadas) en que el vendedor registro ventas,
    con sus agregados neto / IVA / total.
    """
    return query_all(
        """
        SELECT j.fecha,
               COUNT(*)                       AS n_ventas,
               COALESCE(SUM(v.total_neto), 0) AS neto,
               COALESCE(SUM(v.iva), 0)        AS iva,
               COALESCE(SUM(v.total), 0)      AS total
        FROM   ventas v
        JOIN   jornadas j ON j.id = v.jornada_id
        WHERE  v.vendedor_id = %s AND v.estado = 'EMITIDA'
        GROUP BY j.fecha
        ORDER BY j.fecha DESC
        """,
        (vendedor_id,),
    )


# ---------------------------------------------------------------------------
# Capa de consola
# ---------------------------------------------------------------------------
def _money(valor) -> str:
    return f"${Decimal(valor):,.0f}"


def _mostrar_informe_diario(fecha, datos: dict) -> None:
    """HU10: estructura del informe diario en terminal."""
    r = datos["resumen"]
    print()
    print("=" * 60)
    print(f"  INFORME DE VENTAS DEL DIA - {fecha}")
    print("=" * 60)

    n = int(r["n_ventas"] or 0)
    if n == 0:
        print("\n  No hay ventas emitidas en esta jornada.")
        return

    print(f"\n  Ventas emitidas: {n}")
    print(f"  {'Neto:':>18} {_money(r['neto']):>15}")
    print(f"  {'IVA 19%:':>18} {_money(r['iva']):>15}")
    print(f"  {'TOTAL:':>18} {_money(r['total']):>15}")

    print("\n  Totales por tipo de documento:")
    print(f"    {'DOCUMENTO':<10} {'N':>4} {'NETO':>12} {'IVA':>11} {'TOTAL':>13}")
    print("    " + "-" * 53)
    for d in datos["por_documento"]:
        print(
            f"    {d['documento'][:10]:<10} {int(d['n_ventas']):>4} "
            f"{_money(d['neto']):>12} {_money(d['iva']):>11} {_money(d['total']):>13}"
        )

    if datos["facturas"]:
        print("\n  Detalle de facturas:")
        print(f"    {'FOLIO':<12} {'CLIENTE':<22} {'VENDEDOR':<16} {'TOTAL':>10}")
        print("    " + "-" * 64)
        for f in datos["facturas"]:
            folio = f"FAC-{int(f['venta_id']):06d}"
            print(
                f"    {folio:<12} {f['cliente'][:22]:<22} "
                f"{f['vendedor'][:16]:<16} {_money(f['total']):>10}"
            )

    if datos["por_vendedor"]:
        print("\n  Ventas por vendedor:")
        print(f"    {'VENDEDOR':<28} {'N':>4} {'TOTAL':>14}")
        print("    " + "-" * 48)
        for v in datos["por_vendedor"]:
            print(
                f"    {v['vendedor'][:28]:<28} {int(v['n_ventas']):>4} "
                f"{_money(v['total']):>14}"
            )
        top = datos["por_vendedor"][0]
        print(f"\n  >> Vendedor del dia: {top['vendedor']} ({_money(top['total'])})")


def _seleccionar_jornada() -> dict | None:
    """Lista las jornadas recientes y deja elegir una. None si cancela."""
    jornadas = listar_jornadas()
    if not jornadas:
        print("\n  No hay jornadas registradas todavia.")
        pausar()
        return None

    print()
    print(f"  {'N':<3} {'FECHA':<12} {'ESTADO':<9} {'VENTAS':>7} {'TOTAL':>13}")
    print("  " + "-" * 48)
    for i, j in enumerate(jornadas, 1):
        print(
            f"  {i:<3} {str(j['fecha']):<12} {j['estado']:<9} "
            f"{int(j['n_ventas']):>7} {_money(j['total']):>13}"
        )

    ops = {str(i) for i in range(len(jornadas) + 1)}
    op = leer_opcion(ops, "\n  Seleccione N (0 para cancelar): ")
    if op == "0":
        return None
    return jornadas[int(op) - 1]


def ver_informe_diario(usuario: Usuario) -> None:
    """HU10: flujo de consola del informe diario."""
    limpiar()
    encabezado("INFORME DE VENTAS DEL DIA", f"Solicitado por: {usuario.nombre_completo}")
    try:
        jornada = _seleccionar_jornada()
        if jornada is None:
            return
        datos = informe_diario(jornada["id"])
        _mostrar_informe_diario(jornada["fecha"], datos)
    except (DBConfigError, DBConnectionError) as e:
        print(f"\n  ERROR de BD: {e}")
    pausar()


def ver_informe_por_vendedor(usuario: Usuario) -> None:
    """HU11: seleccion de vendedor + informe tabular de sus dias con ventas."""
    limpiar()
    encabezado("INFORME POR VENDEDOR", f"Solicitado por: {usuario.nombre_completo}")
    try:
        vendedores = listar_vendedores_con_ventas()
        if not vendedores:
            print("\n  Ningun vendedor registra ventas todavia.")
            pausar()
            return

        print()
        print(f"  {'N':<3} {'VENDEDOR':<28} {'USUARIO':<12} {'VENTAS':>7}")
        print("  " + "-" * 54)
        for i, v in enumerate(vendedores, 1):
            print(
                f"  {i:<3} {v['nombre_completo'][:28]:<28} "
                f"{v['username'][:12]:<12} {int(v['n_ventas']):>7}"
            )

        ops = {str(i) for i in range(len(vendedores) + 1)}
        op = leer_opcion(ops, "\n  Seleccione N (0 para cancelar): ")
        if op == "0":
            return
        vendedor = vendedores[int(op) - 1]

        dias = dias_con_ventas_de(vendedor["id"])
        print()
        print("=" * 60)
        print(f"  DESEMPENO DE: {vendedor['nombre_completo']}")
        print("=" * 60)
        print(f"  {'FECHA':<12} {'N':>4} {'NETO':>12} {'IVA':>11} {'TOTAL':>13}")
        print("  " + "-" * 56)
        tot_n, tot_total = 0, Decimal("0")
        for d in dias:
            print(
                f"  {str(d['fecha']):<12} {int(d['n_ventas']):>4} "
                f"{_money(d['neto']):>12} {_money(d['iva']):>11} {_money(d['total']):>13}"
            )
            tot_n += int(d["n_ventas"])
            tot_total += Decimal(d["total"])
        print("  " + "-" * 56)
        print(f"  {'TOTAL':<12} {tot_n:>4} {'':>12} {'':>11} {_money(tot_total):>13}")
    except (DBConfigError, DBConnectionError) as e:
        print(f"\n  ERROR de BD: {e}")
    pausar()


def menu_informes(usuario: Usuario) -> None:
    """Submenu de informes. Restringido al Jefe de Ventas."""
    if not usuario.es_jefe:
        print("\n  ERROR: Acceso denegado. Solo el Jefe de Ventas puede ver informes.")
        pausar()
        return

    while True:
        limpiar()
        encabezado(
            "BAZAR LOS MONITOS - Informes de Ventas",
            f"Sesion: {usuario.nombre_completo} ({usuario.username})",
        )
        print("  1. Informe de ventas del dia (HU10)")
        print("  2. Informe filtrado por vendedor (HU11)")
        print("  0. Volver al menu del Jefe")
        print("-" * 60)

        op = leer_opcion({"1", "2", "0"})
        if op == "1":
            ver_informe_diario(usuario)
        elif op == "2":
            ver_informe_por_vendedor(usuario)
        elif op == "0":
            return
