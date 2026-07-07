"""
Módulo de Gestión de Jornadas.
HU8 - Apertura y Cierre de día.
HU9 - Cerrar el día de ventas: finalizar y CONSOLIDAR las ventas del día.
      Autor: Matias Lopez.
"""
from datetime import date
from decimal import Decimal
from src.db import query_one, query_all, execute, DBConnectionError
from src.auth import Usuario
from src.menus.comun import encabezado, leer_opcion, limpiar, pausar


# ---------------------------------------------------------------------------
# HU9 - Consolidacion de ventas del dia
# ---------------------------------------------------------------------------
def consolidar_dia(jornada_id: int) -> dict:
    """
    HU9.1: Consultas de consolidacion (SELECT agregados) de una jornada.

    Capa de datos pura (sin input/print) para poder probarla.
    Solo considera ventas EMITIDA (las ANULADA no suman).

    Devuelve un dict con:
      - 'resumen'   : {n_ventas, neto, iva, total}
      - 'por_documento' : lista de {documento, n_ventas, total}
      - 'por_vendedor'  : lista de {vendedor, n_ventas, total}
    """
    resumen = query_one(
        """
        SELECT COUNT(*)               AS n_ventas,
               COALESCE(SUM(total_neto), 0) AS neto,
               COALESCE(SUM(iva), 0)        AS iva,
               COALESCE(SUM(total), 0)      AS total
        FROM   ventas
        WHERE  jornada_id = %s
          AND  estado = 'EMITIDA'
        """,
        (jornada_id,),
    ) or {"n_ventas": 0, "neto": 0, "iva": 0, "total": 0}

    por_documento = query_all(
        """
        SELECT td.nombre            AS documento,
               COUNT(*)             AS n_ventas,
               COALESCE(SUM(v.total), 0) AS total
        FROM   ventas v
        JOIN   tipos_documento td ON td.id = v.tipo_documento_id
        WHERE  v.jornada_id = %s
          AND  v.estado = 'EMITIDA'
        GROUP BY td.nombre
        ORDER BY total DESC
        """,
        (jornada_id,),
    )

    por_vendedor = query_all(
        """
        SELECT u.nombre_completo    AS vendedor,
               COUNT(*)             AS n_ventas,
               COALESCE(SUM(v.total), 0) AS total
        FROM   ventas v
        JOIN   usuarios u ON u.id = v.vendedor_id
        WHERE  v.jornada_id = %s
          AND  v.estado = 'EMITIDA'
        GROUP BY u.nombre_completo
        ORDER BY total DESC
        """,
        (jornada_id,),
    )

    return {
        "resumen": resumen,
        "por_documento": por_documento,
        "por_vendedor": por_vendedor,
    }


def _mostrar_consolidacion(fecha, datos: dict) -> None:
    """Imprime en consola el resumen consolidado de la jornada (HU9)."""
    r = datos["resumen"]
    print()
    print("=" * 60)
    print(f"  CONSOLIDACION DE VENTAS - {fecha}")
    print("=" * 60)

    n = int(r["n_ventas"] or 0)
    if n == 0:
        print("\n  No se registraron ventas en esta jornada.")
        return

    print(f"\n  Ventas emitidas: {n}")
    print(f"  {'Neto:':>20} ${Decimal(r['neto']):>14,.0f}")
    print(f"  {'IVA 19%:':>20} ${Decimal(r['iva']):>14,.0f}")
    print(f"  {'TOTAL DEL DIA:':>20} ${Decimal(r['total']):>14,.0f}")

    if datos["por_documento"]:
        print("\n  Desglose por tipo de documento:")
        print(f"    {'DOCUMENTO':<12} {'N':>4} {'TOTAL':>16}")
        print("    " + "-" * 34)
        for d in datos["por_documento"]:
            print(
                f"    {d['documento'][:12]:<12} {int(d['n_ventas']):>4} "
                f"${Decimal(d['total']):>14,.0f}"
            )

    if datos["por_vendedor"]:
        print("\n  Desglose por vendedor:")
        print(f"    {'VENDEDOR':<28} {'N':>4} {'TOTAL':>16}")
        print("    " + "-" * 50)
        for v in datos["por_vendedor"]:
            print(
                f"    {v['vendedor'][:28]:<28} {int(v['n_ventas']):>4} "
                f"${Decimal(v['total']):>14,.0f}"
            )

def abrir_dia(usuario: Usuario) -> None:
    """HU8: Verifica y abre la jornada actual."""
    if not usuario.es_jefe:
        print("\n  ERROR: Acceso denegado. Solo el Jefe de Ventas puede abrir el dia.")
        pausar()
        return

    hoy = date.today()

    try:
        jornada_existente = query_one(
            "SELECT id, estado FROM jornadas WHERE fecha = %s",
            (hoy,)
        )

        if jornada_existente:
            print(f"\n  AVISO: Ya existe una jornada registrada para hoy ({hoy}).")
            print(f"  Estado actual de la caja: {jornada_existente['estado']}")
            pausar()
            return

        jornada_id = execute(
            "INSERT INTO jornadas (fecha, estado, supervisor_id) VALUES (%s, 'ABIERTO', %s)",
            (hoy, usuario.id)
        )

        execute(
            "INSERT INTO auditoria_jornadas (jornada_id, usuario_id, accion, observacion) VALUES (%s, %s, 'APERTURA', 'Apertura de turno al inicio del dia')",
            (jornada_id, usuario.id)
        )

        print(f"\n  OK: Dia {hoy} abierto exitosamente.")
        print("  La jornada de ventas ha comenzado.")

    except DBConnectionError as e:
        print(f"\n  ERROR de conexion a la base de datos:\n  {e}")
    except Exception as e:
        print(f"\n  ERROR inesperado al registrar la jornada:\n  {e}")
    
    pausar()

def cerrar_dia(usuario: Usuario) -> None:
    """Cierra la jornada actual si se encuentra abierta."""
    if not usuario.es_jefe:
        print("\n  ERROR: Acceso denegado. Solo el Jefe de Ventas puede cerrar el dia.")
        pausar()
        return

    hoy = date.today()

    try:
        # Primero buscamos si hay una jornada registrada hoy
        jornada_existente = query_one(
            "SELECT id, estado FROM jornadas WHERE fecha = %s",
            (hoy,)
        )

        # Si no hay jornada, no podemos cerrarla
        if not jornada_existente:
            print(f"\n  AVISO: No hay ninguna jornada abierta para hoy ({hoy}).")
            print("  Debes abrir el día antes de poder cerrarlo.")
            pausar()
            return

        # Si ya está cerrada, avisamos
        if jornada_existente['estado'] == 'CERRADO':
            print(f"\n  AVISO: La jornada de hoy ({hoy}) ya fue cerrada previamente.")
            pausar()
            return

        # HU9: consolidamos las ventas del dia ANTES de cerrar.
        datos = consolidar_dia(jornada_existente['id'])
        resumen = datos["resumen"]

        # Si está abierta, la cerramos actualizando el estado y la fecha de cierre
        execute(
            "UPDATE jornadas SET estado = 'CERRADO', fecha_cierre = NOW() WHERE id = %s",
            (jornada_existente['id'],)
        )

        # Registramos el cierre en la auditoría, con el resumen consolidado.
        observacion = (
            f"Cierre de turno. Ventas: {int(resumen['n_ventas'] or 0)}, "
            f"Total del dia: ${Decimal(resumen['total']):,.0f}"
        )
        execute(
            "INSERT INTO auditoria_jornadas (jornada_id, usuario_id, accion, observacion) VALUES (%s, %s, 'CIERRE', %s)",
            (jornada_existente['id'], usuario.id, observacion)
        )

        print(f"\n  OK: Dia {hoy} cerrado exitosamente.")
        print("  Ya no se podrán emitir más ventas por el día de hoy.")

        # HU9: mostramos la consolidacion del dia al jefe.
        _mostrar_consolidacion(hoy, datos)

    except DBConnectionError as e:
        print(f"\n  ERROR de conexion a la base de datos:\n  {e}")
    except Exception as e:
        print(f"\n  ERROR inesperado al cerrar la jornada:\n  {e}")
    
    pausar()

def menu_jornada(usuario: Usuario) -> None:
    """Submenú para administrar la jornada del día."""
    while True:
        limpiar()
        encabezado("BAZAR LOS MONITOS - Gestión de Jornada", f"Responsable: {usuario.nombre_completo}")
        print(f"  Fecha actual: {date.today()}")
        print("-" * 60)
        print("  1. Abrir día (HU8)")
        print("  2. Cerrar día (HU9)")
        print("  0. Volver al menú del Jefe")
        print("-" * 60)
        op = leer_opcion({"1", "2", "0"})
        if op == "1":
            abrir_dia(usuario)
        elif op == "2":
            cerrar_dia(usuario)
        elif op == "0":
            return