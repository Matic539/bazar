"""
Módulo de Gestión de Jornadas.
HU8 - Apertura y Cierre de día.
"""
from datetime import date
from src.db import query_one, execute, DBConnectionError
from src.auth import Usuario
from src.menus.comun import encabezado, leer_opcion, limpiar, pausar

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

        # Si está abierta, la cerramos actualizando el estado y la fecha de cierre
        execute(
            "UPDATE jornadas SET estado = 'CERRADO', fecha_cierre = NOW() WHERE id = %s",
            (jornada_existente['id'],)
        )

        # Registramos el cierre en la auditoría
        execute(
            "INSERT INTO auditoria_jornadas (jornada_id, usuario_id, accion, observacion) VALUES (%s, %s, 'CIERRE', 'Cierre de turno al final del dia')",
            (jornada_existente['id'], usuario.id)
        )

        print(f"\n  OK: Dia {hoy} cerrado exitosamente.")
        print("  Ya no se podrán emitir más ventas por el día de hoy.")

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
        print("  2. Cerrar día")
        print("  0. Volver al menú del Jefe")
        print("-" * 60)
        
        # ¡IMPORTANTE! Aquí se incluye el "2" para permitir la opción en la consola
        op = leer_opcion({"1", "2", "0"})
        if op == "1":
            abrir_dia(usuario)
        elif op == "2":
            cerrar_dia(usuario)
        elif op == "0":
            return