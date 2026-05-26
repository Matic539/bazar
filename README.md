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

```bash
python -m tests.test_auth
```

Deberian pasar las 9 pruebas (login OK por rol, password invalido, usuario inexistente, manejo de error de conexion, etc.).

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
│       ├── vendedor.py
│       ├── jefe.py
│       └── admin.py
└── tests/
    └── test_auth.py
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
