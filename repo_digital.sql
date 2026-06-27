-- ============================================
-- Script PostgreSQL - engin_project
-- Esquema: repositorio
-- ============================================

-- Crear esquema
CREATE SCHEMA repositorio;

-- Tabla: roles
CREATE TABLE repositorio.roles (
    id_rol         SERIAL4 PRIMARY KEY,
    nombre         VARCHAR(50) NOT NULL,
    descripcion    TEXT,
    estado         BOOL DEFAULT TRUE,
    fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla: usuarios
CREATE TABLE repositorio.usuarios (
    id_usuario          SERIAL4 PRIMARY KEY,
    id_rol              INT4 REFERENCES repositorio.roles(id_rol),
    nombres             VARCHAR(100) NOT NULL,
    apellidos           VARCHAR(100) NOT NULL,
    usuario             VARCHAR(50) UNIQUE NOT NULL,
    password_hash       TEXT NOT NULL,
    correo              VARCHAR(120) UNIQUE NOT NULL,
    estado              BOOL DEFAULT TRUE,
    fecha_registro      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla: categorias_documento
CREATE TABLE repositorio.categorias_documento (
    id_categoria   SERIAL4 PRIMARY KEY,
    nombre         VARCHAR(100) NOT NULL,
    descripcion    TEXT,
    estado         BOOL DEFAULT TRUE,
    fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla: documentos
CREATE TABLE repositorio.documentos (
    id_documento        SERIAL4 PRIMARY KEY,
    id_categoria        INT4 REFERENCES repositorio.categorias_documento(id_categoria),
    id_usuario_registro INT4 REFERENCES repositorio.usuarios(id_usuario),
    titulo              VARCHAR(200) NOT NULL,
    descripcion         TEXT,
    codigo              VARCHAR(50),
    fecha_documento     DATE,
    ruta_archivo        TEXT,
    estado              BOOL DEFAULT TRUE,
    fecha_registro      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla: descargas_documento
CREATE TABLE repositorio.descargas_documento (
    id_descarga    SERIAL4 PRIMARY KEY,
    id_documento   INT4 REFERENCES repositorio.documentos(id_documento),
    id_usuario     INT4 REFERENCES repositorio.usuarios(id_usuario),
    fecha_descarga TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla: auditoria
CREATE TABLE repositorio.auditoria (
    id_auditoria   SERIAL4 PRIMARY KEY,
    id_usuario     INT4 REFERENCES repositorio.usuarios(id_usuario),
    tabla_afectada VARCHAR(100),
    accion         VARCHAR(50),
    descripcion    TEXT,
    fecha_accion   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla: comunicados
CREATE TABLE repositorio.comunicados (
    id_comunicado       SERIAL4 PRIMARY KEY,
    id_usuario_registro INT4 REFERENCES repositorio.usuarios(id_usuario),
    titulo              VARCHAR(200) NOT NULL,
    contenido           TEXT,
    fecha_publicacion   DATE,
    dirigido_a          VARCHAR(30),
    estado              BOOL DEFAULT TRUE,
    fecha_registro      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla: respaldos
CREATE TABLE repositorio.respaldos (
    id_respaldo    SERIAL4 PRIMARY KEY,
    id_usuario     INT4 REFERENCES repositorio.usuarios(id_usuario),
    nombre_archivo VARCHAR(255),
    ruta_respaldo  TEXT,
    descripcion    TEXT,
    fecha_respaldo TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    estado         BOOL DEFAULT TRUE
);