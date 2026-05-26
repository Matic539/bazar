-- =====================================================================
--  Usuarios de prueba para HU1 / HU6 / HU12 (login de los tres roles).
--  Passwords hasheadas con SHA-256 (alineado con HU13).
--
--  CREDENCIALES DE PRUEBA:
--    admin   / admin123
--    jefe    / jefe123
--    vende   / vende123
--
--  Ejecutar DESPUES de bazar_monitos_nona.sql
-- =====================================================================
USE bazar_monitos;

-- Reemplaza el password placeholder del admin sembrado en el script base.
UPDATE usuarios
SET password = '240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9'
WHERE username = 'admin';

-- Jefe de Ventas (rol_id = 2) y Vendedor (rol_id = 3).
INSERT INTO usuarios (nombre_completo, username, password, rol_id, estado) VALUES
  (
    'Jefe de Ventas Demo',
    'jefe',
    'e577c004a29a6a084d8e9bc25242bfe08eee016313058aea0cb987f91bf7b1f8',
    2,
    TRUE
  ),
  (
    'Vendedor Demo',
    'vende',
    '1ad6411c0c7d03159718fe5db7230462688551a309af849b5e03edfc6650b030',
    3,
    TRUE
  );
