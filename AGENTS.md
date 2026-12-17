# AGENTS.md — Guía de Contexto del Proyecto

Guía técnica y operativa para agentes y desarrolladores que trabajen en este repositorio.

---

## 1. Resumen del Proyecto

**Sistema de Eventos Deportivos** es una aplicación web educativa desarrollada en Django que implementa una **arquitectura en 3 capas (N-Capas)** combinada con el patrón **MVC** para gestionar deportes (`Deporte`), participantes (`Participante`), eventos deportivos (`Evento`) e inscripciones (`EventoParticipante`).

Documentación complementaria del repositorio:
- `README.md`: descripción general e instalación básica.
- `Arquitectura.md`: diseño detallado de las 3 capas y diagramas.
- `GuiaEstudiante.md`: tutorial paso a paso para agregar nuevas entidades y usar Docker.

---

## 2. Stack Tecnológico y Configuración

- **Lenguaje**: Python 3.9+ (el pipeline de CI prueba `3.9`, `3.10` y `3.11`; `Dockerfile` usa `python:3.10-slim`).
- **Framework**: Django `4.2.27` (`requirements.txt`: `Django==4.2.27`, `asgiref==3.11.0`, `sqlparse==0.5.4`, `typing_extensions==4.15.0`).
- **Base de datos**: SQLite (`db.sqlite3`) configurada en `eventos_deportivos/settings.py`. Aunque `docker-compose.yml` define un servicio `postgres:15-alpine`, `settings.py` no lo consume aún y `requirements.txt` no incluye un driver de PostgreSQL.
- **Frontend**: Django Templates (SSR) + Bootstrap `5.3.0` vía CDN (`eventos/templates/eventos/base.html`) + estilos propios en `static/css/style.css`.
- **Localización**: `LANGUAGE_CODE = 'es-es'`, `TIME_ZONE = 'America/Guayaquil'`, `USE_I18N = True`, `USE_TZ = True`.
- **Contenedores y CI/CD**: `Dockerfile`, `docker-compose.yml` y GitHub Actions (`.github/workflows/ci.yml` en `push` y `pull_request` hacia `main` y `master`).

---

## 3. Estructura del Repositorio

```text
NCapas/
├── manage.py
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── README.md
├── Arquitectura.md
├── GuiaEstudiante.md
├── .github/
│   └── workflows/
│       └── ci.yml                 # Lint, Tests, Migrations, Security, Build
├── eventos_deportivos/            # Configuración principal de Django
│   ├── settings.py
│   ├── urls.py                    # /admin/ y '' -> include('eventos.urls')
│   ├── wsgi.py
│   └── asgi.py
├── eventos/                       # Aplicación principal (app_name = 'eventos')
│   ├── models.py                  # Capa de Datos: Modelos ORM
│   ├── repositories.py            # Capa de Datos: Repositorios
│   ├── services.py                # Capa de Negocio: Servicios y validaciones
│   ├── views.py                   # Capa de Presentación: CBVs y home()
│   ├── forms.py                   # Capa de Presentación: ModelForms
│   ├── urls.py                    # Enrutamiento de la app
│   ├── admin.py                   # Registro en Django Admin
│   ├── apps.py                    # EventosConfig
│   ├── tests.py                   # Pruebas unitarias (actualmente vacío)
│   ├── migrations/
│   │   └── 0001_initial.py
│   └── templates/
│       └── eventos/
│           ├── base.html
│           ├── home.html
│           ├── lista_{deportes,participantes,eventos}.html
│           ├── crear_{deporte,participante,evento}.html
│           ├── detalle_{deporte,participante,evento}.html
│           └── eliminar_{deporte,participante,evento}.html
└── static/
    └── css/
        └── style.css
```

---

## 4. Arquitectura en 3 Capas, Modelo de Datos y Reglas de Negocio

### Flujo obligatorio entre capas

```text
Views / Forms (Presentación) -> Services (Lógica de Negocio) -> Repositories (Acceso a Datos) -> Models (Django ORM)
```

### Responsabilidades por capa

- **Capa de Presentación** (`eventos/views.py`, `eventos/forms.py`, `eventos/templates/`):
  - Recibe peticiones HTTP, valida formato/limpieza básica en `ModelForm`, invoca los métodos de `*Service`, captura `django.core.exceptions.ValidationError` y notifica mediante `django.contrib.messages`.
  - No debe contener lógica de negocio ni consultar el ORM directamente en flujos de negocio.
- **Capa de Lógica de Negocio** (`eventos/services.py`):
  - Clases `DeporteService`, `ParticipanteService` y `EventoService` con métodos `@staticmethod`.
  - Centraliza validaciones y reglas de negocio; lanza `ValidationError` ante incumplimientos.
- **Capa de Acceso a Datos** (`eventos/models.py`, `eventos/repositories.py`):
  - Clases `DeporteRepository`, `ParticipanteRepository` y `EventoRepository` con métodos `@staticmethod`.
  - Encapsulan las consultas al ORM de Django, devuelven `None` o `False` cuando ocurre `DoesNotExist`, y optimizan lecturas con `select_related` y `prefetch_related`.

### Modelos (`eventos/models.py`)

- `Deporte`: `nombre` (`unique=True`), `descripcion` (opcional), `fecha_creacion`.
- `Participante`: `nombre`, `apellido`, `email` (`unique=True`, `EmailValidator`), `telefono` (opcional), `fecha_creacion`, `@property nombre_completo`.
- `Evento`: `nombre`, `deporte` (`ForeignKey` a `Deporte`, `on_delete=models.CASCADE`), `fecha`, `lugar`, `descripcion` (opcional), `participantes` (`ManyToManyField` a `Participante` mediante `through='EventoParticipante'`), `fecha_creacion`.
- `EventoParticipante`: `evento`, `participante`, `fecha_inscripcion`, `numero_inscripcion` (opcional), con `unique_together = ['evento', 'participante']`.

### Reglas de negocio implementadas (`eventos/services.py`)

- **Deporte**: el `nombre` (tras `strip()`) es obligatorio y único; no se puede eliminar un deporte que tenga eventos asociados.
- **Participante**: `nombre`, `apellido` y `email` son obligatorios; el `email` se normaliza con `strip().lower()`, debe contener `@` y ser único.
- **Evento**: `nombre`, `lugar` y `deporte` existente son obligatorios; no se puede crear un evento ni actualizar su `fecha` al pasado; no se pueden inscribir participantes en eventos pasados ni inscribir dos veces al mismo participante en un evento.

---

## 5. Comandos de Compilación, Ejecución, Pruebas y CI

### Entorno local

> **Importante**: no usar la carpeta `venv/` versionada en el repositorio (corresponde a un entorno de macOS con Python 3.9.6). Crear un entorno virtual local en `.venv`:

```bash
python -m venv .venv
```

Activación:
- **Windows (PowerShell)**: `.venv\Scripts\Activate.ps1`
- **Linux / macOS**: `source .venv/bin/activate`

Instalación y ejecución local:

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser  # opcional
python manage.py runserver
```

URLs locales:
- Aplicación web: `http://127.0.0.1:8000/`
- Panel de administración: `http://127.0.0.1:8000/admin/`

### Verificación, migraciones y pruebas (`.github/workflows/ci.yml`)

```bash
python manage.py check
python manage.py makemigrations
python manage.py makemigrations --check --dry-run   # Gate obligatorio en CI
python manage.py test --verbosity=2                 # En CI tiene continue-on-error: true
python manage.py collectstatic --noinput            # Falla actualmente sin STATIC_ROOT (continue-on-error: true en CI)
```

### Lint y escaneo de seguridad (CI)

```bash
# Errores críticos de sintaxis / nombres indefinidos (bloqueante en CI)
flake8 eventos/ eventos_deportivos/ --count --select=E9,F63,F7,F82 --show-source --statistics

# Estilo y complejidad (no bloqueante en CI con --exit-zero)
flake8 eventos/ eventos_deportivos/ --count --exit-zero --max-complexity=10 --max-line-length=127 --statistics

# Escaneo de vulnerabilidades en dependencias (continue-on-error: true en CI)
safety check --file requirements.txt
```

### Docker

```bash
docker-compose build
docker-compose up -d
docker-compose exec web python manage.py migrate
docker-compose down
```

---

## 6. Convenciones de Código y Guía para Nuevas Entidades

### Convenciones generales

- **Idioma**: español en nombres de modelos, campos, URLs, templates, mensajes al usuario, comentarios y docstrings.
- **Nomenclatura de clases**:
  - `<Entidad>`, `<Entidad>Repository`, `<Entidad>Service`, `<Entidad>Form`, `<Entidad>Admin`.
  - Vistas basadas en clases: `<Entidad>ListView`, `<Entidad>CreateView`, `<Entidad>DetailView`, `<Entidad>UpdateView`, `<Entidad>DeleteView`.
- **Métodos en Repositories**: inglés para CRUD estándar (`get_all`, `get_by_id`, `get_by_<campo>`, `create`, `update`, `delete`) y español para consultas o acciones de dominio (`get_futuros`, `get_pasados`, `agregar_participante`, `remover_participante`).
- **Métodos en Services**: español (`obtener_todos`, `obtener_por_id`, `obtener_futuros`, `obtener_pasados`, `obtener_por_deporte`, `crear`, `actualizar`, `eliminar`, `inscribir_participante`, `desinscribir_participante`).
- **Rutas (`eventos/urls.py`, `app_name = 'eventos'`)**: `lista_<plural>`, `crear_<singular>`, `detalle_<singular>`, `editar_<singular>`, `eliminar_<singular>`.
- **Templates**: ubicados en `eventos/templates/eventos/`, extienden `eventos/base.html` y usan Bootstrap 5.3. `CreateView` y `UpdateView` reutilizan `crear_<singular>.html` diferenciando modo creación/edición con `{% if object %}`.
- **Estilo Python**: compatible con `flake8` con `--max-line-length=127` y `--max-complexity=10`.

### Orden estándar para agregar una nueva entidad

1. Definir el modelo en `eventos/models.py` y ejecutar `python manage.py makemigrations` + `python manage.py migrate`.
2. Crear `<Entidad>Repository` en `eventos/repositories.py`.
3. Crear `<Entidad>Service` en `eventos/services.py` con las validaciones de negocio.
4. Crear `<Entidad>Form` en `eventos/forms.py`.
5. Implementar las CBVs en `eventos/views.py` delegando al servicio.
6. Registrar las rutas en `eventos/urls.py`.
7. Crear los templates en `eventos/templates/eventos/`.
8. Registrar el modelo en `eventos/admin.py`.
9. Agregar los enlaces de navegación en `eventos/templates/eventos/base.html`.
10. Añadir pruebas unitarias en `eventos/tests.py`.

---

## 7. Hallazgos, Deuda Técnica y Trampas Conocidas (Gotchas)

- **Bug en `DeleteView` con Django 4.2**: `DeporteDeleteView`, `ParticipanteDeleteView` y `EventoDeleteView` en `eventos/views.py` sobrescriben `delete()` en lugar de `form_valid()`. Desde Django 4.0, las peticiones `POST` en `DeleteView` ejecutan `form_valid()`, por lo que actualmente se omite `*Service.eliminar()` (incluida la validación que impide eliminar un `Deporte` con eventos asociados).
- **Inscripciones no conectadas en la UI**: `EventoService.inscribir_participante` y `EventoService.desinscribir_participante` existen y `EventoDetailView` envía `todos_participantes` al contexto, pero `eventos/urls.py` y `eventos/templates/eventos/detalle_evento.html` no tienen rutas ni formularios para inscribir o desinscribir participantes desde la interfaz web (solo es posible desde `/admin/`).
- **Suite de pruebas vacía**: `eventos/tests.py` solo contiene la plantilla inicial sin tests implementados.
- **Entorno `venv/` de macOS rastreado en Git**: aunque `venv/` figura en `.gitignore`, varios archivos de `venv/` (Python 3.9.6 de macOS) están versionados en Git. No utilizarlo en Windows/Linux ni commitear cambios dentro de esa carpeta.
- **Regla `/static` en `.gitignore`**: `static/css/style.css` ya está rastreado en Git, pero `.gitignore` incluye `/static`, por lo que nuevos archivos estáticos serán ignorados salvo que se ajuste `.gitignore` o se agreguen explícitamente.
- **Desfase entre `settings.py` y Docker/producción**: `eventos_deportivos/settings.py` mantiene `SECRET_KEY` embebida, `DEBUG = True`, `ALLOWED_HOSTS = []` y SQLite fijo; no lee las variables de entorno definidas en `docker-compose.yml`, no configura `STATIC_ROOT` (provoca error en `collectstatic`) y `requirements.txt` carece de `psycopg2` para PostgreSQL.
- **Detalles menores de arquitectura y lint**:
  - `DetailView.get_object()` en `eventos/views.py` devuelve `None` cuando no encuentra el registro en lugar de lanzar `Http404`.
  - `EventoForm.__init__` en `eventos/forms.py` consulta `Deporte.objects.all()` directamente en vez de usar `DeporteService.obtener_todos()`.
  - Existen imports sin usar en el código actual (`timezone` en `eventos/models.py`, `List` en `eventos/repositories.py` y `eventos/services.py`, `get_object_or_404` en `eventos/views.py`).
