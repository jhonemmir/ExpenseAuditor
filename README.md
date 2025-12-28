# 🧾 Sistema de Auditoría de Gastos Inteligente (AI-Powered)

> **Autor:** [Jhon Emmir Cundumi](https://www.linkedin.com/in/emmir)  
> *Analista y Desarrollador de Software | Especialista en Automatización y Backend*

---

## 📖 Descripción del Proyecto

Este es un sistema **Full Stack** diseñado para automatizar el proceso de auditoría financiera corporativa. Soluciona problemas críticos como la digitación manual de recibos, la detección de fraude por duplicados y la normalización de divisas extranjeras.

El núcleo del sistema utiliza una arquitectura asíncrona basada en **Eventos y Tareas en Segundo Plano** para procesar imágenes mediante **OCR (Tesseract)** sin bloquear la experiencia del usuario, garantizando escalabilidad y alto rendimiento.

## 🚀 Características Principales (Key Features)

* **🛡️ Detección de Fraude (Anti-Duplicados):**
    * Implementación de "Huella Digital" mediante Hashing **SHA-256**.
    * Bloquea automáticamente la subida de recibos idénticos, incluso si tienen nombres de archivo diferentes.

* **🧠 OCR Contextual Inteligente:**
    * Motor de extracción basado en **Tesseract OCR**.
    * Algoritmo de búsqueda por prioridad: Detecta palabras clave (`TOTAL`, `PAGAR`, `NETO`) para mayor precisión, con fallback a detección de máximos.
    * **Lista Blanca de Comercios:** Identificación automática de cadenas reconocidas (Éxito, Olímpica, D1, etc.).

* **💰 Motor Financiero Multi-Divisa:**
    * Soporte para transacciones en **COP, USD y EUR**.
    * Conversión automática a Pesos Colombianos (COP) consultando tasas de cambio en tiempo real (simulado).

* **📊 Reportes Ejecutivos:**
    * Módulo de generación de Excel (`.xlsx`) en memoria usando **Pandas** y **OpenPyxl**.
    * Descarga directa de reportes auditados listos para el área contable.

* **⚡ Arquitectura Moderna:**
    * **Backend Asíncrono:** Uso de `BackgroundTasks` de FastAPI para no bloquear el hilo principal.
    * **Frontend Reactivo:** Interfaz SPA construida con **Vue.js 3** y animaciones fluidas con **GSAP**.
    * **Infraestructura como Código:** Despliegue contenerizado 100% con **Docker** y **Docker Compose**.

---

## 🛠️ Stack Tecnológico

| Área | Tecnologías |
| :--- | :--- |
| **Backend** | Python 3.9, FastAPI, SQLAlchemy, Pydantic |
| **Base de Datos** | PostgreSQL 15 (Dockerizada) |
| **IA / OCR** | Tesseract OCR 5, Pillow, RegEx Avanzado |
| **Data Processing** | Pandas, OpenPyxl, NumPy |
| **Frontend** | Vue.js 3 (Composition API), TailwindCSS, GSAP |
| **Infraestructura** | Docker, Docker Compose |
| **Herramientas** | Git, Adminer (Gestión visual de BD) |

---

## ⚙️ Instalación y Despliegue

Este proyecto está diseñado para correr en cualquier entorno que soporte Docker, sin necesidad de instalar Python o PostgreSQL localmente.

### Prerrequisitos
* [Docker](https://www.docker.com/products/docker-desktop) y Docker Compose instalados.

### Pasos para correr el proyecto

1.  **Clonar el repositorio:**
    ```bash
    git clone [https://github.com/jhonemmir/ExpenseAuditor.git]
    cd expense-auditor
    ```

2.  **Construir y levantar los contenedores:**
    ```bash
    docker-compose up --build
    ```
    *(La primera vez tomará unos minutos mientras descarga la imagen de Tesseract y compila las librerías).*

3.  **Acceder a la Aplicación:**
    * 🌐 **Frontend (Web App):** Abrir el archivo `frontend/index.html` en tu navegador o visitar `http://localhost:8000/frontend/index.html` (si serviste estáticos).
    * 📄 **Documentación API (Swagger):** [http://localhost:8000/docs](http://localhost:8000/docs)
    * 🗄️ **Gestor de Base de Datos (Adminer):** [http://localhost:8080](http://localhost:8080)
        * *Sistema:* PostgreSQL
        * *Servidor:* `db`
        * *Usuario:* `admin`
        * *Contraseña:* `password123`
        * *Base de datos:* `expense_audit`

---

## 🧪 Cómo Usar el Sistema (Demo Flow)

1.  **Subir un Recibo:**
    * Selecciona la moneda del recibo (COP/USD).
    * Arrastra una imagen (`.jpg` o `.png`) a la zona de carga.
    * *Nota: Intenta subir la misma imagen dos veces para probar el bloqueo de fraude.*

2.  **Procesamiento (Backend):**
    * El sistema recibirá el archivo y mostrará el estado **PROCESSING**.
    * Internamente, el OCR leerá la imagen y extraerá los datos.

3.  **Resultados:**
    * En unos segundos, la tabla se actualizará automáticamente (Polling).
    * Verás el comercio detectado, el monto original y la conversión a COP.
    * El estado cambiará a **APPROVED** (verde) o **MANUAL_REVIEW** (naranja).

4.  **Exportación:**
    * Haz clic en el botón **"Descargar Excel"** para obtener el reporte final.

---

## 📂 Estructura del Proyecto

```text
/expense-auditor
├── /app
│   ├── main.py            # Entrypoint de la API
│   ├── models.py          # Modelos ORM (SQLAlchemy)
│   ├── schemas.py         # Esquemas Pydantic (Validación)
│   ├── ocr_service.py     # Lógica Core de IA y OCR
│   ├── report_service.py  # Generador de Excel
│   └── database.py        # Conexión a BD
├── /frontend
│   ├── index.html         # Vista Principal
│   └── script.js          # Lógica Vue.js separada
├── /db
│   └── init.sql           # Script de inicialización SQL
├── Dockerfile             # Receta de la imagen Python + Tesseract
├── docker-compose.yml     # Orquestación de servicios
└── requirements.txt       # Dependencias
```
---

## 📂 Estructura del Proyecto

Este proyecto es de uso libre para fines educativos y de portafolio.

---

¿Te interesa mi perfil? Contáctame en LinkedIn o escríbeme a jhonemmir@gmail.com.
