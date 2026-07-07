# Bazar "Los monitos de la Nona"

App de terminal en Python + MySQL para gestionar las ventas del bazar.

**Equipo:** Mario Aguirre, Isaias Baeza, Matias Lopez

---

## Requisitos

- Python 3.10+
- MySQL 8.x (recomendado via XAMPP, accesible desde http://localhost/phpmyadmin)
- Git

---

## Instalacion

### 1. Clonar el repo

```bash
git clone https://github.com/Matic539/bazar.git
cd bazar
```

### 2. Crear y activar entorno virtual

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate
```

**Windows (CMD):**
```cmd
python -m venv .venv
.venv\Scripts\activate
```

**Linux / Mac:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Salir del entorno virtual**
```cmd
deactivate
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Configurar credenciales

Copia `.env.example` a `.env` y ajusta segun tu MySQL local:

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=tu_password
DB_NAME=bazar_monitos
```

### 5. Crear la base de datos

En phpMyAdmin > pestana SQL, ejecuta en orden:

1. `sql/bazar_monitos_nona.sql` (crea la BD y todas las tablas)
2. `sql/seed_usuarios_demo.sql` (siembra usuarios de prueba con hashes reales)

---

## Como correr la app

```bash
python main.py
```

**Credenciales de prueba:**

| Usuario | Password   | Rol               |
|---------|------------|-------------------|
| admin   | admin123   | Administrador     |
| jefe    | jefe123    | Jefe de Ventas    |
| vende   | vende123   | Vendedor          |

---

## Como correr las pruebas

Cada modulo de pruebas se corre por separado (requieren la BD creada y el seed cargado):

```bash
python -m tests.test_auth        # HU1/HU6/HU12 - login por rol
python -m tests.test_jornada     # HU8/HU9  - apertura y cierre de dia
python -m tests.test_productos   # HU7      - CRUD de productos
python -m tests.test_ventas      # HU2/HU3  - registro de ventas y busqueda
python -m tests.test_documentos  # HU4/HU5  - boletas y facturas
python -m tests.test_informes    # HU10/HU11 - informes de ventas
python -m tests.test_usuarios    # HU13     - gestion de usuarios
```

---

## Estructura del proyecto

```
bazar_app/
├── main.py                    # Entry point (login + dispatcher)
├── requirements.txt
├── .env.example               # Plantilla de credenciales
├── .env                       # Credenciales locales (NO subir a git)
├── README.md
├── sql/
│   ├── bazar_monitos_nona.sql   # Esquema de la BD
│   └── seed_usuarios_demo.sql   # Usuarios de prueba
├── src/
│   ├── db.py                  # Conexion MySQL + helpers
│   ├── auth.py                # Autenticacion + hash SHA-256
│   └── menus/
│       ├── comun.py           # Helpers de UI
│       ├── vendedor.py        # Menu del vendedor
│       ├── jefe.py            # Menu del jefe de ventas
│       ├── admin.py           # Menu del administrador
│       ├── jornada.py         # HU8/HU9  - abrir/cerrar dia
│       ├── productos.py       # HU7      - CRUD de productos
│       ├── registrar_venta.py # HU2/HU3  - carrito y busqueda
│       ├── documentos.py      # HU4/HU5  - boletas y facturas
│       ├── informes.py        # HU10/HU11 - informes de ventas
│       └── usuarios.py        # HU13     - gestion de usuarios
└── tests/
    ├── test_auth.py
    ├── test_jornada.py
    ├── test_productos.py
    ├── test_ventas.py
    ├── test_documentos.py
    ├── test_informes.py
    └── test_usuarios.py
```

---

## Como actualizar el repo

**Antes de empezar a trabajar:**

```bash
git pull origin main
```

**Al terminar tu tarea:**

```bash
git add .
git commit -m "HUx: descripcion breve de lo que hiciste"
git push origin main
```

> **Importante:** nunca subas el archivo `.env` (esta en `.gitignore`). Solo se sube `.env.example`.
