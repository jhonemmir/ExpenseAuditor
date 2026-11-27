# 🧾 Sistema de Auditoría de Gastos Inteligente

![CI](https://github.com/jhonemmir/ExpenseAuditor/actions/workflows/ci.yml/badge.svg)

> **Autor:** [Jhon Emmir Cundumi](https://www.linkedin.com/in/emmir)
> *Analista y Desarrollador de Software | Especialista en Automatización y Backend*

---

## 📖 Descripción

Sistema **Full Stack** para automatizar la auditoría de gastos corporativos: sube una foto del recibo y el sistema extrae el comercio y el monto con OCR, detecta duplicados por huella digital y normaliza el valor a COP para el reporte contable. Cada usuario autenticado ve solo sus gastos; los administradores auditan los de toda la organización.

El procesamiento se encola en **Redis** y lo consume un **worker ARQ** independiente, con reintentos y backoff; el frontend hace *polling* hasta que el recibo queda auditado.

<p align="center">
  <img src="docs/demo.gif" alt="Demo: login, dashboard con recibos auditados y reporte Excel" width="900">
</p>
<p align="center"><em>Login, auditoría de recibos y descarga de reportes en tiempo real.</em></p>

## 🚀 Características

* **⚙️ Cola de procesamiento (Redis + ARQ):**
  * La API solo **encola** el trabajo (`receipt-{id}` idempotente) y responde `201`; el OCR corre en un worker separado.
  * **Reintentos** con backoff exponencial (3 intentos); en el último se marca `failed` y se registra el motivo.
  * Si Redis no está disponible, la subida responde `503` y **no deja registros huérfanos** que bloqueen el reintento.
  * Redis con **AOF** y volumen propio: los trabajos pendientes sobreviven a un reinicio del servicio.

* **🔐 Autenticación y roles (JWT):**
  * Registro y login con **JWT HS256**; contraseñas con **bcrypt** (pre-hash SHA-256 para aceptar cualquier longitud).
  * Roles `admin` / `employee`: el primer usuario registrado obtiene `admin` (bootstrap).
  * **Aislamiento por usuario:** cada empleado lista, exporta y elimina solo sus gastos; el admin ve los de todos.
  * Endpoints protegidos con `OAuth2PasswordBearer` (botón **Authorize** en Swagger).

* **🛡️ Detección de duplicados (anti-fraude):**
  * Huella digital **SHA-256 del contenido** (no del nombre del archivo).
  * Restricción `UNIQUE` en base de datos: dos subidas simultáneas del mismo archivo no pueden colarse (se captura `IntegrityError` y se responde `409`).

* **🧠 OCR contextual:**
  * **Tesseract 5** (`spa+eng`) con preprocesamiento por `--psm 6`.
  * Parser de totales por prioridad: busca `TOTAL A PAGAR`, `NETO`, `VALOR A PAGAR`; descarta `SUBTOTAL`, `IVA`, `PROPINA`, `CAMBIO`.
  * Parser monetario consciente de la convención colombiana: `45.000 → 45000`, `1.234,56 → 1234.56` (no `45.0`).
  * Lista blanca de comercios (Éxito, Olímpica, D1, etc.) con fallback a la primera línea útil.
  * `confidence_score` calculado a partir de señales reales, no hardcodeado.

* **💰 Multi-divisa real:**
  * COP, USD y EUR.
  * Tasas desde [open.er-api.com](https://open.er-api.com) con caché de 1 hora y *fallback* documentado si la API no responde.

* **📊 Reporte ejecutivo:**
  * Excel (`.xlsx`) en memoria con **Pandas + OpenPyxl**, cabeceras con estilo, autofiltro y panel congelado.
  * Incluye estado, confianza y motivo de rechazo.

* **⚡ Arquitectura:**
  * FastAPI + SQLAlchemy 2 + PostgreSQL 15.
  * **Redis + ARQ** para la cola; worker separado con `asyncio.to_thread` para el OCR bloqueante.
  * Vue 3 + Tailwind + GSAP servidos por el propio backend (sin CORS ni CDN de build).
  * Docker Compose con healthchecks, volúmenes compartidos (uploads/logs), Redis persistente y usuario no-root.

---

## 🛠️ Stack

| Área | Tecnologías |
| :--- | :--- |
| **Backend** | Python 3.9, FastAPI, SQLAlchemy, Pydantic, JWT, bcrypt |
| **Base de Datos** | PostgreSQL 15 |
| **IA / OCR** | Tesseract OCR 5, Pillow, RegEx |
| **Data Processing** | Pandas, OpenPyxl |
| **Cola** | Redis 7, ARQ |
| **Migraciones** | Alembic |
| **Frontend** | Vue 3 (Composition API), TailwindCSS, GSAP |
| **Infraestructura** | Docker, Docker Compose |
| **Calidad** | Ruff, Pytest, GitHub Actions |

---

## ⚙️ Instalación y despliegue

### Prerrequisitos
* Docker y Docker Compose.

### Pasos

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/jhonemmir/ExpenseAuditor.git
   cd ExpenseAuditor
   ```

2. **Configurar variables de entorno (opcional):**
   ```bash
   cp .env.example .env
   # Genera un SECRET_KEY real para JWT:
   # openssl rand -hex 32
   ```
   Sin `.env` se usan los valores por defecto de `docker-compose.yml` (solo para desarrollo).

3. **Levantar los contenedores:**
   ```bash
   docker compose up --build
   ```
   El servicio `migrate` aplica las migraciones de Alembic antes de arrancar
   `web` y `worker`. No hace falta crear tablas a mano.

4. **Acceder:**
   * 🌐 **Aplicación:** [http://localhost:8000](http://localhost:8000)
   * 📄 **Swagger:** [http://localhost:8000/docs](http://localhost:8000/docs)
   * ❤️ **Healthcheck:** [http://localhost:8000/health](http://localhost:8000/health)
   * 🗄️ **Adminer:** [http://localhost:8080](http://localhost:8080)
     * Sistema: PostgreSQL · Servidor: `db` · Usuario: `admin` · Contraseña: `password123` · BD: `expense_audit`

### Servicios de Docker Compose

| Servicio | Puerto | Función |
| :--- | :--- | :--- |
| `migrate` | — | Aplica `alembic upgrade head` y termina |
| `web` | `8000` | API FastAPI + frontend |
| `worker` | — | Consume la cola ARQ y ejecuta el OCR |
| `db` | `5432` | PostgreSQL 15 |
| `redis` | interno | Cola de trabajos (AOF persistente) |
| `adminer` | `8080` | Gestión visual de la BD |

> ⚠️ El baseline de Alembic crea el esquema desde cero. Si tienes un volumen
> antiguo creado con `init.sql`, en desarrollo usa `docker compose down -v`.
> Si el esquema ya coincide con el baseline, márcalo sin recrear:
> `docker compose run --rm migrate alembic stamp head`.

---

## 🧪 Demo

1. **Registra la primera cuenta:** obtiene rol `admin`. Las siguientes serán `employee`.
2. Inicia sesión; el token se guarda y la sesión persiste al recargar.
3. Elige la moneda (COP / USD / EUR) y arrastra un recibo JPG, PNG o WebP (máx. 5 MB).
4. El registro aparece como **PROCESSING**. La API lo encola en Redis (`receipt-{id}`) y el worker ARQ lo procesa; el frontend consulta cada 3 s hasta que termina.
5. El estado pasa a **APPROVED** o **MANUAL_REVIEW** (si no se detectó monto). Si el OCR falla tras 3 intentos, pasa a **FAILED** — nunca se queda colgado.
6. Sube la **misma imagen** otra vez: verás el bloqueo `409` por duplicado.
7. Como admin, la tabla muestra la columna **Usuario** y el Excel incluye los gastos de todos.
8. Descarga el reporte con **"Descargar Excel"**.

> 💡 **Ver la cola en acción:** `docker compose stop worker`, sube un recibo y verás que queda en
> `processing`. Al hacer `docker compose start worker`, el trabajo pendiente se procesa.
> Comprueba con `docker compose exec redis redis-cli ZCARD arq:queue`.

### Ejecutar tests

Suite actual: **53 tests** (auth, cola/reintentos, parsers OCR, validación de imágenes, reporte y migraciones).

```bash
docker compose run --rm --no-deps --user root \
  -v "$PWD/tests:/app/tests:ro" web \
  sh -c "pip install -q pytest==8.0.0 && pytest -q"
```

O en local (con Python 3.9 y dependencias instaladas):

```bash
pip install -r requirements-dev.txt
ruff check .
ruff format --check .
DATABASE_URL=sqlite:// pytest -q
```

---

## 🔄 Integración continua

El workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) corre en cada
push/PR a `main`/`master` y en ejecuciones manuales:

| Job | Qué valida |
| :--- | :--- |
| `lint` | `ruff check` + `ruff format --check` |
| `test` | 53 tests con SQLite (sin servicios externos) |
| `migrations` | `alembic upgrade head`, `alembic check`, `downgrade base` y `upgrade head` sobre PostgreSQL 15 |
| `integration` | Stack real: PostgreSQL + Redis + API + worker + Tesseract. Registro, subida, OCR, aislamiento por usuario, `409` y Excel |
| `docker` | Build de la imagen, validación de Compose e import de `app.main` |

El job de integración usa [`scripts/smoke_test.py`](scripts/smoke_test.py):
genera un recibo, lo sube autenticado y espera a que el worker lo procese.

Comandos locales equivalentes:

```bash
pip install -r requirements-dev.txt
ruff check .
ruff format --check .
pytest -q

# Con PostgreSQL real:
DATABASE_URL=postgresql://... alembic upgrade head
DATABASE_URL=postgresql://... alembic check
```

---

## 📂 Estructura

```text
/ExpenseAuditor
├── /app
│   ├── main.py             # Endpoints, validación y montaje del frontend
│   ├── auth.py             # Registro, login, /me y listado de usuarios
│   ├── security.py         # bcrypt, JWT y dependencias de autorización
│   ├── models.py           # Modelos ORM
│   ├── schemas.py          # Esquemas Pydantic
│   ├── ocr_service.py      # OCR + parsers + auditoría
│   ├── task_queue.py       # Pool Redis y enqueue idempotente
│   ├── tasks.py            # Job ARQ con reintentos
│   ├── worker.py           # WorkerSettings (arq app.worker.WorkerSettings)
│   ├── currency_service.py # Tasas de cambio con caché y fallback
│   ├── report_service.py   # Generación de Excel
│   ├── database.py         # Engine/Sesión (DATABASE_URL)
│   ├── logger.py           # Logging a stdout y archivo
│   └── utils.py            # Hash SHA-256
├── /frontend
│   ├── index.html
│   └── script.js
├── /.github
│   └── /workflows
│       └── ci.yml          # Lint, tests, migraciones, integración y Docker
├── /docs
│   └── demo.gif            # Demo visual del README
├── /scripts
│   └── smoke_test.py       # E2E usado por el job de integración
├── /migrations
│   ├── env.py              # Carga DATABASE_URL y Base.metadata
│   ├── script.py.mako
│   └── /versions
│       └── 0001_initial.py # Baseline del esquema
├── alembic.ini
├── ruff.toml
├── pytest.ini
├── /tests                  # Pytest: auth, cola, parsers, validación, reporte y migraciones
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── requirements-dev.txt
└── .env.example
```

---

## 🔐 Configuración

| Variable | Default | Descripción |
| :--- | :--- | :--- |
| `DATABASE_URL` | `postgresql://...@db/expense_audit` | Conexión a PostgreSQL |
| `POSTGRES_USER/PASSWORD/DB` | `admin/password123/expense_audit` | Credenciales de la BD |
| `ALLOWED_ORIGINS` | `http://localhost:8000,...` | Orígenes CORS permitidos |
| `EXCHANGE_API_URL` | `https://open.er-api.com/v6/latest` | API de tasas |
| `SECRET_KEY` | `dev-secret-change-me` | Clave de firma JWT (**cámbiala**) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Vida útil del token |
| `REDIS_URL` | `redis://redis:6379/0` | Conexión a Redis |
| `QUEUE_ENABLED` | `true` | `false` usa `BackgroundTasks` (dev/tests) |
| `LOG_DIR` | `<proyecto>/logs` | Directorio de logs |
| `UPLOAD_DIR` | `<proyecto>/uploads` | Directorio de imágenes |

### Endpoints de autenticación

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `POST` | `/auth/register` | Crea usuario (el primero es `admin`) |
| `POST` | `/auth/login` | Login OAuth2 form → `access_token` |
| `GET` | `/auth/me` | Usuario autenticado |
| `GET` | `/auth/users` | Listado de usuarios (solo admin) |

---

## 🗃️ Migraciones (Alembic)

El esquema vive en `migrations/versions/`. En Compose, el servicio `migrate`
ejecuta `alembic upgrade head` y solo después arrancan `web` y `worker`
(condición `service_completed_successfully`).

```bash
# Aplicar migraciones manualmente
docker compose run --rm migrate alembic upgrade head

# Nueva migración a partir de cambios en app/models.py
# (reconstruye la imagen y monta migrations/ para que el archivo quede en el host)
docker compose build migrate
docker compose run --rm -v "$PWD/migrations:/app/migrations" migrate \
  alembic revision --autogenerate -m "descripcion"

# Estado e historial
docker compose run --rm migrate alembic current
docker compose run --rm migrate alembic history

# Revertir la última
docker compose run --rm migrate alembic downgrade -1

# Verificar que modelos y BD están sincronizados (ideal para CI)
docker compose run --rm migrate alembic check
```

En local, sin Compose:

```bash
pip install -r requirements-dev.txt
DATABASE_URL=postgresql://... alembic upgrade head
```

> `alembic check` compara `Base.metadata` con la base real. Si no reporta
> operaciones nuevas, los modelos y las migraciones están alineados.

---

## 🧭 Decisiones de diseño

* **Hash del contenido, no del nombre:** renombrar el archivo no evade el control; además el `UNIQUE` hace la garantía atómica.
* **`DECIMAL` para dinero:** nunca `Float` en valores monetarios.
* **Cola idempotente:** el job se identifica como `receipt-{id}`; reencolar el mismo gasto no duplica trabajo.
* **Reintentos en el worker:** 3 intentos con backoff exponencial; el fallo definitivo se persiste como `failed` con el motivo.
* **OCR fuera del event loop:** el worker usa `asyncio.to_thread` porque Tesseract y Pillow son bloqueantes.
* **Sesión propia en el worker:** la sesión del request se cierra al responder; reutilizarla produce `Session is closed`.
* **Redis con AOF y volumen:** los trabajos pendientes sobreviven a un reinicio del servicio.
* **Fallo de encolado limpio:** si Redis no responde, se borra el registro y la imagen para que el usuario pueda reintentar sin chocar con el `409` de duplicados.
* **Validación con Pillow:** el `Content-Type` es falsificable; se verifica que el archivo sea una imagen real y se limita a 5 MB / 40 MP.
* **Tasas con caché + fallback:** una API externa caída no debe romper la auditoría.
* **Frontend servido por FastAPI:** mismo origen, sin CORS abierto ni URLs `localhost` hardcodeadas.
* **JWT en `Authorization: Bearer`:** evita CSRF por cookies; el token se guarda en `localStorage` (ver limitaciones).
* **bcrypt con pre-hash SHA-256:** bcrypt ignora todo después de 72 bytes; el pre-hash evita truncamientos silenciosos.
* **Autorización en la consulta SQL:** el filtro `WHERE user_id = :id` se aplica en la base de datos, no en el frontend.
* **Roles simples:** `admin` audita todo; `employee` solo lo propio. El primer registro es admin para evitar seeds manuales.
* **Alembic como única fuente de verdad:** se eliminaron `db/init.sql` y `Base.metadata.create_all()`; el servicio `migrate` aplica el esquema.
* **Migrar antes de servir:** `web` y `worker` dependen de `migrate` con `service_completed_successfully`, así nunca arrancan contra un esquema desactualizado.

## ⚠️ Limitaciones conocidas

* **Un worker por defecto:** `max_jobs=2` porque el OCR es CPU-intensivo. Se puede escalar con `docker compose up -d --scale worker=3`, pero cada réplica consume CPU.
* **Timeout y threads:** ARQ cancela la coroutine al vencer `job_timeout`, pero un `asyncio.to_thread` en curso no se puede interrumpir; para cancelación real haría falta un proceso por trabajo.
* **Reconexión de Redis:** si Redis no está disponible cuando arranca la API, el pool queda sin conectar hasta reiniciar el contenedor. El worker sí reintenta la conexión.
* **Registro público:** cualquiera puede crear una cuenta `employee`. Para producción conviene deshabilitarlo o exigir invitación. No hay verificación de email ni recuperación de contraseña.
* **Sin revocación ni refresh tokens:** el logout borra el token del cliente; un token robado sigue válido hasta expirar (60 min por defecto).
* **Token en `localStorage`:** simple para la demo, expuesto a XSS. Producción: cookie `httpOnly` + `Secure` + `SameSite`.
* **Sin rate limiting en login:** pendiente de Redis + límite por IP/email contra fuerza bruta.
* **Bootstrap del admin:** el "primer usuario" se determina por conteo; dos registros simultáneos en una BD vacía podrían crear dos admins. En producción el admin se crea por seed/migración.

---

## 📝 Licencia

Uso libre para fines educativos y de portafolio.

---

¿Te interesa mi perfil? Contáctame en [LinkedIn](https://www.linkedin.com/in/emmir) o escríbeme a jhonemmir@gmail.com.
