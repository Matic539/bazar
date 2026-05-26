-- =====================================================================
--  Sistema de Ventas - Bazar "Los monitos de la Nona"
--  Motor: MySQL 8.x  |  Stack: Python + MySQL + phpMyAdmin
--  Autores: Mario Aguirre, Isaias Baeza, Matias Lopez
-- =====================================================================
--  NOTAS DE DISENO
--  - Motor InnoDB + utf8mb4 (soporta tildes, enie y emojis).
--  - Inventario INFINITO: no hay control de stock (segun requerimiento).
--  - IVA fijo 19%: los totales se guardan calculados desde la app.
--  - 'subtotal' del detalle es COLUMNA GENERADA (cantidad * precio_unitario),
--    asi nunca queda inconsistente.
--  - FK contables en RESTRICT (no permite borrar padres con historial).
--  - ventas -> detalle_venta en CASCADE (borrar venta borra su detalle).
-- =====================================================================

-- ---------------------------------------------------------------------
-- 0) Creacion de la base de datos
-- ---------------------------------------------------------------------
DROP DATABASE IF EXISTS bazar_monitos;
CREATE DATABASE bazar_monitos
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE bazar_monitos;

-- ---------------------------------------------------------------------
-- 1) ROLES
-- ---------------------------------------------------------------------
CREATE TABLE roles (
  id          INT          NOT NULL AUTO_INCREMENT,
  nombre      VARCHAR(50)  NOT NULL,
  descripcion VARCHAR(255) NULL,
  CONSTRAINT pk_roles PRIMARY KEY (id),
  CONSTRAINT uq_roles_nombre UNIQUE (nombre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- 2) USUARIOS
-- ---------------------------------------------------------------------
CREATE TABLE usuarios (
  id              INT          NOT NULL AUTO_INCREMENT,
  nombre_completo VARCHAR(150) NOT NULL,
  username        VARCHAR(50)  NOT NULL,
  password        VARCHAR(255) NOT NULL,
  rol_id          INT          NOT NULL,
  estado          BOOLEAN      NOT NULL DEFAULT TRUE,
  fecha_creacion  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT pk_usuarios PRIMARY KEY (id),
  CONSTRAINT uq_usuarios_username UNIQUE (username),
  CONSTRAINT fk_usuarios_rol
    FOREIGN KEY (rol_id) REFERENCES roles (id)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_usuarios_rol ON usuarios (rol_id);

-- ---------------------------------------------------------------------
-- 3) CATEGORIAS DE PRODUCTO
-- ---------------------------------------------------------------------
CREATE TABLE categorias_producto (
  id          INT          NOT NULL AUTO_INCREMENT,
  nombre      VARCHAR(100) NOT NULL,
  descripcion VARCHAR(255) NULL,
  CONSTRAINT pk_categorias PRIMARY KEY (id),
  CONSTRAINT uq_categorias_nombre UNIQUE (nombre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- 4) PRODUCTOS
-- ---------------------------------------------------------------------
CREATE TABLE productos (
  id             INT            NOT NULL AUTO_INCREMENT,
  sku            VARCHAR(50)    NOT NULL,
  nombre         VARCHAR(150)   NOT NULL,
  descripcion    VARCHAR(255)   NULL,
  precio         DECIMAL(12,2)  NOT NULL DEFAULT 0,
  categoria_id   INT            NULL,
  activo         BOOLEAN        NOT NULL DEFAULT TRUE,
  fecha_registro DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT pk_productos PRIMARY KEY (id),
  CONSTRAINT uq_productos_sku UNIQUE (sku),
  CONSTRAINT fk_productos_categoria
    FOREIGN KEY (categoria_id) REFERENCES categorias_producto (id)
    ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT chk_productos_precio CHECK (precio >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_productos_categoria ON productos (categoria_id);
CREATE INDEX idx_productos_nombre    ON productos (nombre);

-- ---------------------------------------------------------------------
-- 5) CLIENTES  (para facturas; las boletas pueden no tener cliente)
-- ---------------------------------------------------------------------
CREATE TABLE clientes (
  id           INT          NOT NULL AUTO_INCREMENT,
  razon_social VARCHAR(150) NOT NULL,
  rut          VARCHAR(12)  NULL,
  giro         VARCHAR(150) NULL,
  direccion    VARCHAR(255) NULL,
  telefono     VARCHAR(20)  NULL,
  correo       VARCHAR(150) NULL,
  CONSTRAINT pk_clientes PRIMARY KEY (id),
  CONSTRAINT uq_clientes_rut UNIQUE (rut)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- 6) JORNADAS  (apertura / cierre de dia)
-- ---------------------------------------------------------------------
CREATE TABLE jornadas (
  id             INT       NOT NULL AUTO_INCREMENT,
  fecha          DATE      NOT NULL,
  estado         VARCHAR(10) NOT NULL DEFAULT 'ABIERTO',
  fecha_apertura DATETIME  NOT NULL DEFAULT CURRENT_TIMESTAMP,
  fecha_cierre   DATETIME  NULL,
  supervisor_id  INT       NOT NULL,
  CONSTRAINT pk_jornadas PRIMARY KEY (id),
  CONSTRAINT uq_jornadas_fecha UNIQUE (fecha),
  CONSTRAINT fk_jornadas_supervisor
    FOREIGN KEY (supervisor_id) REFERENCES usuarios (id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT chk_jornadas_estado CHECK (estado IN ('ABIERTO','CERRADO'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_jornadas_supervisor ON jornadas (supervisor_id);
CREATE INDEX idx_jornadas_estado     ON jornadas (estado);

-- ---------------------------------------------------------------------
-- 7) TIPOS DE DOCUMENTO  (BOLETA / FACTURA)
-- ---------------------------------------------------------------------
CREATE TABLE tipos_documento (
  id          INT         NOT NULL AUTO_INCREMENT,
  nombre      VARCHAR(20) NOT NULL,
  descripcion VARCHAR(255) NULL,
  CONSTRAINT pk_tipos_documento PRIMARY KEY (id),
  CONSTRAINT uq_tipos_documento_nombre UNIQUE (nombre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- 8) VENTAS
-- ---------------------------------------------------------------------
CREATE TABLE ventas (
  id                INT            NOT NULL AUTO_INCREMENT,
  codigo_venta      VARCHAR(30)    NOT NULL,
  vendedor_id       INT            NOT NULL,
  jornada_id        INT            NOT NULL,
  tipo_documento_id INT            NOT NULL,
  cliente_id        INT            NULL,
  fecha_venta       DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  total_neto        DECIMAL(12,2)  NOT NULL DEFAULT 0,
  iva               DECIMAL(12,2)  NOT NULL DEFAULT 0,
  total             DECIMAL(12,2)  NOT NULL DEFAULT 0,
  estado            VARCHAR(10)    NOT NULL DEFAULT 'EMITIDA', 
  CONSTRAINT pk_ventas PRIMARY KEY (id),
  CONSTRAINT uq_ventas_codigo UNIQUE (codigo_venta),
  CONSTRAINT fk_ventas_vendedor
    FOREIGN KEY (vendedor_id) REFERENCES usuarios (id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_ventas_jornada
    FOREIGN KEY (jornada_id) REFERENCES jornadas (id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_ventas_tipo_documento
    FOREIGN KEY (tipo_documento_id) REFERENCES tipos_documento (id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_ventas_cliente
    FOREIGN KEY (cliente_id) REFERENCES clientes (id)
    ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT chk_ventas_estado CHECK (estado IN ('EMITIDA','ANULADA'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_ventas_vendedor ON ventas (vendedor_id);
CREATE INDEX idx_ventas_jornada  ON ventas (jornada_id);
CREATE INDEX idx_ventas_tipo_doc ON ventas (tipo_documento_id);
CREATE INDEX idx_ventas_cliente  ON ventas (cliente_id);

-- ---------------------------------------------------------------------
-- 9) DETALLE DE VENTA
-- ---------------------------------------------------------------------
CREATE TABLE detalle_venta (
  id              INT            NOT NULL AUTO_INCREMENT,
  venta_id        INT            NOT NULL,
  producto_id     INT            NOT NULL,
  cantidad        INT            NOT NULL,
  precio_unitario DECIMAL(12,2)  NOT NULL,
  subtotal        DECIMAL(14,2)  AS (cantidad * precio_unitario) STORED,
  CONSTRAINT pk_detalle_venta PRIMARY KEY (id),
  CONSTRAINT fk_detalle_venta
    FOREIGN KEY (venta_id) REFERENCES ventas (id)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_detalle_producto
    FOREIGN KEY (producto_id) REFERENCES productos (id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT chk_detalle_cantidad CHECK (cantidad > 0),
  CONSTRAINT chk_detalle_precio   CHECK (precio_unitario >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_detalle_venta    ON detalle_venta (venta_id);
CREATE INDEX idx_detalle_producto ON detalle_venta (producto_id);

-- ---------------------------------------------------------------------
-- 10) AUDITORIA DE JORNADAS  (registro de apertura / cierre)
-- ---------------------------------------------------------------------
CREATE TABLE auditoria_jornadas (
  id          INT          NOT NULL AUTO_INCREMENT,
  jornada_id  INT          NOT NULL,
  usuario_id  INT          NOT NULL,
  accion      VARCHAR(15)  NOT NULL,
  fecha       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  observacion VARCHAR(255) NULL,
  CONSTRAINT pk_auditoria PRIMARY KEY (id),
  CONSTRAINT fk_auditoria_jornada
    FOREIGN KEY (jornada_id) REFERENCES jornadas (id)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_auditoria_usuario
    FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT chk_auditoria_accion CHECK (accion IN ('APERTURA','CIERRE'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_auditoria_jornada ON auditoria_jornadas (jornada_id);
CREATE INDEX idx_auditoria_usuario ON auditoria_jornadas (usuario_id);

-- =====================================================================
--  DATOS INICIALES (SEED)
-- =====================================================================

-- Roles base
INSERT INTO roles (nombre, descripcion) VALUES
  ('Administrador', 'Gestiona usuarios y configuracion del sistema'),
  ('Jefe de Ventas', 'Administra productos, abre/cierra jornada y ve informes'),
  ('Vendedor', 'Registra ventas y emite documentos tributarios');

-- Tipos de documento
INSERT INTO tipos_documento (nombre, descripcion) VALUES
  ('BOLETA',  'Documento sin datos de cliente'),
  ('FACTURA', 'Documento con datos del cliente y desglose de IVA');

-- Usuario administrador inicial
-- IMPORTANTE: reemplazar el password por un hash real
INSERT INTO usuarios (nombre_completo, username, password, rol_id, estado) VALUES
  ('Administrador del Sistema', 'admin', 'CAMBIAR_POR_HASH', 1, TRUE);

-- Categoria por defecto
INSERT INTO categorias_producto (nombre, descripcion) VALUES
  ('General', 'Categoria por defecto');
