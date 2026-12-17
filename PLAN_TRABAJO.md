# PLAN_TRABAJO.md — Plan Maestro de Arquitectura, Despliegue en 3 PCs y ADRs

Plan maestro para transformar el **Sistema de Eventos Deportivos** (actualmente un monolito Django con SQLite) en una arquitectura de **3 niveles físicos en Docker sobre LAN**, corregir los bugs e inconsistencias detectadas, completar todas las funcionalidades, dividir el trabajo sin conflictos en **3 ramas Git** y documentar/validar la batería de **ADRs (MADR 4.0.0)** conforme a la rúbrica de la asignatura *Arquitectura de Software (DSOF_4069)*.

---

## 1. Diagnóstico y Correcciones al Proyecto Actual

Tras auditar el código fuente, los templates, Docker y el pipeline de CI, estos son los puntos que **no funcionan o no aplican tal como están** para un despliegue distribuido en 3 computadoras físicas:

1. **Arquitectura actual (3 capas lógicas) vs. objetivo (3 niveles físicos)**:
   - Hoy todo corre en un único proceso Django (`Presentación -> Services -> Repositories -> Models`) sobre SQLite. En 3 PCs, la capa de **Presentación (PC 1)** no puede importar modelos ni consultar la base de datos directamente; debe consumir la **Capa de Negocio (PC 2)** por HTTP/REST.
2. **SQLite incompatible con el nivel de datos físico en PC 3**:
   - `eventos_deportivos/settings.py` fija `ENGINE: django.db.backends.sqlite3` (`db.sqlite3`).
   - `requirements.txt` no incluye `psycopg2-binary`, aunque `docker-compose.yml` declare `postgres:15-alpine`.
3. **Configuración de Django no apta para red ni producción en Docker**:
   - `ALLOWED_HOSTS = []`, `SECRET_KEY` embebida y `DEBUG = True` fijos en `settings.py`.
   - Falta lectura de variables de entorno (`DB_*`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SECRET_KEY`, `DEBUG`).
   - Falta `STATIC_ROOT` en `settings.py` (actualmente `python manage.py collectstatic --noinput` falla).
   - `Dockerfile` y `docker-compose.yml` usan `python manage.py runserver` en lugar de un servidor WSGI (`gunicorn`).
4. **Bug crítico en `DeleteView` (Django 4.2)**:
   - `DeporteDeleteView`, `ParticipanteDeleteView` y `EventoDeleteView` en `eventos/views.py` sobrescriben `delete()` en lugar de `form_valid()`.
   - Desde Django 4.0, las peticiones `POST` de `DeleteView` ejecutan `form_valid()`, por lo que actualmente se omite `*Service.eliminar()`. Esto permite eliminar un `Deporte` aunque tenga eventos asociados, rompiendo la regla de negocio.
5. **Funcionalidades incompletas en la interfaz web**:
   - `EventoService.inscribir_participante()` y `EventoService.desinscribir_participante()` existen en `eventos/services.py`, pero no tienen endpoints/vistas, rutas ni formularios en `eventos/templates/eventos/detalle_evento.html`.
   - `EventoService.obtener_futuros()` y `EventoService.obtener_pasados()` (además de `obtener_por_deporte()`) no están expuestos como filtros en `eventos/templates/eventos/lista_eventos.html`.
6. **Violaciones menores de capas, manejo de errores y pruebas**:
   - `EventoForm.__init__` en `eventos/forms.py` consulta `Deporte.objects.all()` directamente en vez de pasar por `DeporteService.obtener_todos()`.
   - `DetailView.get_object()` en `eventos/views.py` retorna `None` en lugar de lanzar `Http404` cuando no encuentra el registro.
   - `eventos/tests.py` está vacío y `.github/workflows/ci.yml` tiene `continue-on-error: true` en el job `test`.
   - Existen imports sin usar (`timezone` en `eventos/models.py`, `List` en `eventos/repositories.py` y `eventos/services.py`, `get_object_or_404` en `eventos/views.py`).
7. **Deuda de repositorio y empaquetado Docker**:
   - La carpeta `venv/` (entorno de macOS con Python 3.9.6) está rastreada en Git pese a figurar en `.gitignore`.
   - `.gitignore` incluye `/static`, lo que ignora nuevos archivos estáticos.
   - No existe `.dockerignore`: sin él, `COPY . .` empaqueta `.git/`, `venv/` y `db.sqlite3` dentro de la imagen.

---

## 2. Arquitectura Objetivo en 3 Computadoras (Docker sobre LAN)

Cada integrante despliega físicamente un nivel en su computadora dentro de la misma red local (`LAN / Wi-Fi`, IPs privadas `192.168.x.x`):

```text
+-------------------------------------------------------------------------+
|                    PC 1 — NIVEL WEB / PRESENTACIÓN                      |
|                    IP: <IP_PC1>  (Expuesta: :80)                        |
|                                                                         |
|  [Usuario / Navegador]                                                  |
|         |  HTTP :80                                                     |
|         v                                                               |
|  +-----------------------+       +-----------------------------------+  |
|  | Contenedor: nginx     | ----> | Contenedor: web-ui                |  |
|  | (nginx:1.25-alpine)   | :8000 | (Django UI + Gunicorn, stateless) |  |
|  | - Sirve /static/      |       | - Templates Bootstrap 5.3         |  |
|  | - X-Request-ID        |       | - Validación sintáctica (Forms)   |  |
|  | - Proxy inverso       |       | - Cliente HTTP -> api_client.py   |  |
|  +-----------------------+       | - SIN acceso ni driver de BD      |  |
|                                  +-----------------------------------+  |
+----------------------------------------------------|--------------------+
                                                     | HTTP REST (:8001)
                                                     | /api/v1/ + X-Request-ID
                                                     v
+-------------------------------------------------------------------------+
|                 PC 2 — NIVEL DE APLICACIÓN / NEGOCIO                    |
|                 IP: <IP_PC2>  (Solo acepta tráfico desde <IP_PC1>:8001) |
|                                                                         |
|  +-------------------------------------------------------------------+  |
|  | Contenedor: api-negocio (Django 4.2.27 + DRF + Gunicorn)          |  |
|  |                                                                   |  |
|  |  API Views (serializers) -> Services (@transaction.atomic)        |  |
|  |                          -> Repositories -> Models (ORM)          |  |
|  |  - Autoridad única de reglas de negocio y validaciones            |  |
|  +-------------------------------------------------------------------+  |
+----------------------------------------------------|--------------------+
                                                     | TCP :5432 (psycopg2)
                                                     | Solo desde <IP_PC2>
                                                     v
+-------------------------------------------------------------------------+
|                     PC 3 — NIVEL DE DATOS                               |
|                     IP: <IP_PC3>  (Solo acepta tráfico desde <IP_PC2>)  |
|                                                                         |
|  +-------------------------------------------------------------------+  |
|  | Contenedor: db (postgres:15-alpine)                               |  |
|  | - Base de datos: eventos_db                                       |  |
|  | - Volumen persistente: postgres_data                              |  |
|  | - pg_hba.conf + Firewall: bloquea <IP_PC1>, permite solo <IP_PC2> |  |
|  | - Healthcheck: pg_isready                                         |  |
|  +-------------------------------------------------------------------+  |
+-------------------------------------------------------------------------+
```

### Reglas estructurales de la topología

- **PC 1 (`presentacion/`, `nginx` + `web-ui`)**:
  - Único nivel expuesto a los navegadores (puerto `80`).
  - Sesiones/mensajes Flash sin estado en servidor (`SESSION_ENGINE = 'django.contrib.sessions.backends.signed_cookies'`).
  - Se comunica únicamente con `BACKEND_API_URL=http://<IP_PC2>:8001/api/v1`. No tiene `DB_HOST`, `DB_PASSWORD` ni acceso a red hacia PC 3.
- **PC 2 (`eventos/` + DRF, `api-negocio`)**:
  - Expone únicamente la API REST `/api/v1/` en el puerto `8001`.
  - Mantiene las capas cerradas internas (`API Views -> Services -> Repositories -> Models`) y aplica `@transaction.atomic` en los métodos de escritura de `Services`.
  - Es el único nodo autorizado para conectarse a `<IP_PC3>:5432`.
- **PC 3 (`postgres:15-alpine`, `db`)**:
  - Expone `5432` restringido por `pg_hba.conf` y firewall del sistema operativo únicamente a `<IP_PC2>` y `127.0.0.1`.
- **Simulación integrada en 1 PC (`docker-compose.local.yml`)**:
  - Antes de desplegar en las 3 PCs físicas, el repositorio incluirá un `docker-compose.local.yml` con 3 redes Docker aisladas (`red_web`, `red_app`, `red_datos`) donde `web-ui` solo pertenece a `red_web` y `red_app` (sin `red_datos`), `api-negocio` conecta `red_app` y `red_datos`, y `db` vive únicamente en `red_datos`.

---

## 3. Contrato REST (`/api/v1/`) y Funcionalidades Completas

Este contrato desacopla el trabajo de **PC 1 (Presentación)** y **PC 2 (Negocio)** para que ambos integrantes desarrollen y prueben en paralelo (PC 1 puede usar mocks con el mismo esquema mientras PC 2 implementa los endpoints).

### Endpoints de la API (`/api/v1/`)

| Recurso | Método y Ruta | Parámetros / Cuerpo JSON | Respuesta exitosa | Errores posibles |
| :--- | :--- | :--- | :--- | :--- |
| Salud | `GET /api/v1/health/` | — | `200` `{"status": "ok", "database": "ok"}` | `503` si PC 3 no responde |
| Resumen | `GET /api/v1/resumen/` | — | `200` totales (`total_deportes`, `total_eventos`, `total_participantes`) + `eventos_futuros` (máx. 5) | `500`/`503` |
| Deportes | `GET /api/v1/deportes/` | — | `200` lista de deportes | — |
| Deportes | `POST /api/v1/deportes/` | `{"nombre": str, "descripcion": str\|null}` | `201` deporte creado | `400` nombre vacío/duplicado |
| Deportes | `GET /api/v1/deportes/<id>/` | — | `200` detalle + `eventos` asociados | `404` |
| Deportes | `PUT /api/v1/deportes/<id>/` | `{"nombre": str, "descripcion": str\|null}` | `200` deporte actualizado | `400`, `404` |
| Deportes | `DELETE /api/v1/deportes/<id>/` | — | `204` sin contenido | `404`, `409` si tiene eventos asociados |
| Participantes | `GET /api/v1/participantes/` | — | `200` lista de participantes | — |
| Participantes | `POST /api/v1/participantes/` | `{"nombre", "apellido", "email", "telefono"}` | `201` participante creado | `400` email inválido/duplicado o campos vacíos |
| Participantes | `GET /api/v1/participantes/<id>/` | — | `200` detalle + `eventos` inscritos | `404` |
| Participantes | `PUT /api/v1/participantes/<id>/` | `{"nombre", "apellido", "email", "telefono"}` | `200` participante actualizado | `400`, `404` |
| Participantes | `DELETE /api/v1/participantes/<id>/` | — | `204` sin contenido | `404` |
| Eventos | `GET /api/v1/eventos/` | `?filtro=todos\|futuros\|pasados&deporte_id=<id>` | `200` lista filtrada de eventos | `400` filtro inválido |
| Eventos | `POST /api/v1/eventos/` | `{"nombre", "deporte_id", "fecha", "lugar", "descripcion"}` | `201` evento creado | `400` fecha en el pasado o deporte inexistente |
| Eventos | `GET /api/v1/eventos/<id>/` | — | `200` detalle + `inscripciones` (participante, `fecha_inscripcion`, `numero_inscripcion`) | `404` |
| Eventos | `PUT /api/v1/eventos/<id>/` | `{"nombre", "deporte_id", "fecha", "lugar", "descripcion"}` | `200` evento actualizado | `400` fecha en el pasado, `404` |
| Eventos | `DELETE /api/v1/eventos/<id>/` | — | `204` sin contenido | `404` |
| Inscripciones | `POST /api/v1/eventos/<id>/inscripciones/` | `{"participante_id": int, "numero_inscripcion": str\|null}` | `201` inscripción creada | `400` evento pasado, `404`, `409` participante ya inscrito |
| Inscripciones | `DELETE /api/v1/eventos/<id>/inscripciones/<participante_id>/` | — | `204` sin contenido | `404` |

### Formato uniforme de error y cabeceras

- **Cuerpo de error estándar**:
  ```json
  {
    "detail": "Mensaje legible de regla de negocio o error.",
    "errors": {
      "campo": ["Detalle por campo si aplica."]
    }
  }
  ```
- **Correlación entre niveles**: Nginx genera `X-Request-ID` si no viene en la petición; `web-ui` lo reenvía hacia `api-negocio`; `api-negocio` lo incluye en sus logs y en la cabecera de respuesta.

### Checklist de funcionalidades completas (W)

- [ ] **Inicio (`home`)**: tarjetas de conteo (`Deportes`, `Eventos`, `Participantes`) y tabla de los próximos 5 eventos futuros.
- [ ] **Deportes**: listar, crear, ver detalle (con sus eventos), editar y eliminar **bloqueando** la eliminación si tiene eventos asociados (mensaje claro en UI).
- [ ] **Participantes**: listar, crear, ver detalle (con sus eventos inscritos), editar y eliminar; normalización de email (`strip().lower()`), validación de formato y unicidad.
- [ ] **Eventos**: listar con filtros (`Todos`, `Futuros`, `Pasados` y por `Deporte`), crear, ver detalle, editar y eliminar; impedir fechas en el pasado en creación y edición.
- [ ] **Inscripciones desde UI (`detalle_evento.html`)**: formulario para inscribir participante (con `numero_inscripcion` opcional) y botón para desinscribir; impedir inscripción a eventos pasados o inscripciones duplicadas.
- [ ] **Validación en dos niveles**: PC 1 valida sintaxis/campos requeridos para UX; PC 2 es autoridad final ante cualquier petición directa a `/api/v1/`.

---

## 4. Validación de ADRs (Material UTPL DSOF_4069 — MADR 4.0.0)

### 4.1 Evaluación de la batería de ADRs del PDF frente a este proyecto

El documento de la asignatura presenta 44 ADRs distribuidos en 7 estilos. No todos aplican a nuestro contexto educativo de **3 PCs en LAN con Django + PostgreSQL**: copiar decisiones innecesarias generaría el antipatrón *Problem-solution mismatch* (§7.2).

| Origen en el PDF | ADR de referencia | ¿Aplica? | Decisión para nuestro proyecto |
| :--- | :--- | :--- | :--- |
| **Estilo 3 (3 capas / N capas)** | `NC-001` (3 niveles físicos aislados) | **Sí (central)** | Se adapta a 3 PCs en LAN con Docker: PC 1 (Nginx + UI), PC 2 (API Django), PC 3 (PostgreSQL), sin paso directo PC 1 -> PC 3. |
| **Estilo 3 (3 capas / N capas)** | `NC-002` (Proxy inverso L7 + autoescalado) | **Parcial** | Se adopta Nginx como proxy inverso en PC 1 (`nginx` + estáticos); **no** aplica autoescalado cloud porque tenemos 3 nodos fijos en LAN. |
| **Estilo 3 (3 capas / N capas)** | `NC-003` / `NC-004` (Caché distribuida Redis) | **Propuesto (`proposed`)** | No es obligatorio para el MVP en 3 PCs, pero sirve como ADR en estado `proposed` (planificado para fase 2 si crecen lecturas). |
| **Estilo 3 (3 capas / N capas)** | `NC-005` (Primaria + réplicas lectura) | **No** | Volumen bajo en LAN; una instancia PostgreSQL 15 en PC 3 basta sin complejidad de replicación ni consistencia eventual. |
| **Estilo 3 / Estilo 2** | `NC-006` / `CAP-006` (Nivel/Gateway de IA LLM) | **No** | El sistema no usa inferencia LLM en producción; mencionarlo como implementado sería ficticio. |
| **Estilo 2 (Arquitectura en capas)** | `CAP-001`, `CAP-002`, `CAP-005` | **Sí (en PC 2)** | PC 2 mantiene capas cerradas (`API Views -> Services -> Repositories -> Models`), frontera transaccional en `Services` y *fitness function* en CI. |
| **Estilo 1 (Cliente-Servidor)** | `CS-001`, `CS-002`, `CS-004`, `CS-005` | **Sí (adaptado)** | SSR en PC 1 (`CS-001` MPA clásica), contrato REST OpenAPI entre PC 1 y PC 2 (`CS-002`), PC 1 stateless (`CS-004`), PC 2 autoridad de validación (`CS-005`). |
| **Estilos 4–7 (SOA, MS, Limpia, Hexagonal)** | `SOA-*`, `MS-*`, `LIM-*`, `HEX-*` | **No (fuera de estilo)** | El proyecto sigue explícitamente **N-Capas + MVC**; introducir ESB, Kubernetes, Sagas o Hexagonal completa sobredimensionaría el alcance. |

### 4.2 Catálogo oficial de 6 ADRs a redactar en `docs/adr/`

Cumple los requisitos de la sección 9 del PDF: **5–7 ADRs**, **al menos 1 ADR reemplazado** (`superseded by`), **al menos 1 ADR en `proposed`** y **al menos 1 *fitness function* automatizada en CI**, usando la plantilla **MADR 4.0.0** en español con **Y-statement** en `Más información` y declaración de uso de IA.

| Archivo | Estado | Responsable | Resumen de la decisión |
| :--- | :--- | :--- | :--- |
| `docs/adr/0001-monolito-django-sqlite-inicial.md` | `superseded by ADR-0002` (fecha `2025-12-16`) | Integrante 1 | Documenta la arquitectura inicial del repositorio (Django monolítico SSR + SQLite en un solo nodo) y las causas por las que dejó de ser suficiente para el despliegue en 3 PCs. |
| `docs/adr/0002-despliegue-tres-niveles-fisicos-docker.md` | `accepted` (`supersedes: ADR-0001`) | Integrante 2 | Adopta despliegue físico en 3 computadoras con Docker (PC 1 Nginx+UI, PC 2 API de Negocio, PC 3 PostgreSQL) y aislamiento de tráfico PC 1 -> PC 2 -> PC 3 (`NC-001` + `ADR-06`). |
| `docs/adr/0003-contrato-rest-y-validacion-autoritativa.md` | `accepted` | Integrante 1 | Define el contrato REST OpenAPI `/api/v1/` entre PC 1 y PC 2, UI stateless (`signed_cookies`) y validación autoritativa en PC 2 con validación sintáctica previa en PC 1 (`CS-002` + `CS-005`). |
| `docs/adr/0004-capas-cerradas-transacciones-y-fitness-functions.md` | `accepted` | Integrante 2 | Exige capas cerradas en PC 2 (`API Views -> Services -> Repositories -> Models`), atomicidad con `@transaction.atomic` en `Services`, y verificación automática mediante *fitness function* en CI (`CAP-002` + `CAP-005`). |
| `docs/adr/0005-postgresql-nivel-datos-dedicado.md` | `accepted` | Integrante 3 | Migra de SQLite embebido a PostgreSQL 15 en PC 3 con configuración por variables de entorno, restricciones SQL (`UNIQUE`, `FK`) y control de acceso por IP en `pg_hba.conf`. |
| `docs/adr/0006-cache-distribuida-y-observabilidad-entre-niveles.md` | `proposed` | Integrante 3 | Propone caché `cache-aside` con Redis (`NC-004`) y correlación distribuida completa (`traceparent` / OpenTelemetry) si la latencia p95 supera el umbral o el número de nodos crece; incluye experimento de confirmación. |
| `docs/adr/README.md` | Índice vivo | Integrante 3 | *Decision log* tabular y resumen completo en **Y-statements** de los 6 ADRs. |

### 4.3 Checklist de cumplimiento de la rúbrica (25 puntos — §9.2 del PDF)

Cada ADR redactado debe verificar estos puntos antes de aprobar su Pull Request:

1. **Significancia y contexto (5 pts)**: justificar con ≥ 1 criterio de Zimmermann (§1.2), indicar reversibilidad (puerta de 1 vía o 2 vías, §1.7) y contexto neutral ligado a *concerns* de los interesados.
2. **Drivers y opciones (5 pts)**: drivers expresados como características de **ISO/IEC 25010:2023** o escenarios de 6 partes priorizados; ≥ 2 opciones reales al mismo nivel de abstracción (prohibido *Dummy Alternative*).
3. **Justificación y trade-offs (5 pts)**: *rationale* que conecte cada driver con la opción elegida; consecuencias buenas, malas y neutras explícitas; **Y-statement** incluido y nivel de confianza declarado (prohibido *Fairy Tale*, *Sales Pitch* y *Free Lunch Coupon*).
4. **Verificación y trazabilidad (5 pts)**: sección `Confirmación` accionable o automatizada (*fitness function*, prueba de integración o verificación de red), vistas **4+1** afectadas, enlaces a ADRs relacionados y condición o fecha de revisión.
5. **Forma, proceso y ciclo de vida (5 pts)**: plantilla MADR 4.0.0 completa y breve (1–3 páginas), metadatos (`status`, `date`, `decision-makers`, `consulted`, `informed`), evidencia de revisión cruzada por otro integrante (sin antipatrones *Pass Through* / *Copy Edit*), respeto a inmutabilidad de `ADR-0001` y declaración del uso de IA en `Más información` (§8).

---

## 5. División del Trabajo en 3 Integrantes y 3 Ramas Git (Cero Conflictos)

Para que los 3 integrantes trabajen en paralelo sin conflictos de *merge*, cada rama tiene **propiedad exclusiva** sobre sus carpetas y archivos:

| Integrante / Rama | Responsabilidad Principal | Propiedad Exclusiva de Archivos | Entregables Técnicos y de ADR |
| :--- | :--- | :--- | :--- |
| **Integrante 1**<br>`feat/nivel-presentacion-pc1` | **PC 1: Nivel Web / Presentación + Nginx** | `presentacion/**`<br>`deploy/pc1-presentacion/**`<br>`static/**`<br>`docs/adr/0001-monolito-django-sqlite-inicial.md`<br>`docs/adr/0003-contrato-rest-y-validacion-autoritativa.md` | - Proyecto/app Django de presentación stateless (`signed_cookies`) con `api_client.py` hacia `BACKEND_API_URL`.<br>- Templates completos: filtros en `lista_eventos.html` (`todos`/`futuros`/`pasados`/deporte) e inscribir/desinscribir en `detalle_evento.html`.<br>- Manejo de errores HTTP `400`/`404`/`409`/`503` con `django.contrib.messages`.<br>- `nginx.conf` (sirve `/static/`, añade `X-Request-ID`, proxy a `web-ui:8000`) + `docker-compose.yml` de PC 1.<br>- Tests de vistas/formularios con mocks HTTP + *fitness function* que verifique que `presentacion/` no importa `psycopg2` ni `django.db.models`.<br>- Redactar ADR-0001 y ADR-0003 + revisar ADRs del Integrante 2. |
| **Integrante 2**<br>`feat/nivel-negocio-pc2` | **PC 2: Nivel de Negocio / API REST + Tests + CI** | `eventos/**`<br>`eventos_deportivos/**`<br>`requirements.txt`<br>`Dockerfile`<br>`deploy/pc2-negocio/**`<br>`docs/api/openapi.yaml`<br>`.github/workflows/ci.yml`<br>`docs/adr/0002-despliegue-tres-niveles-fisicos-docker.md`<br>`docs/adr/0004-capas-cerradas-transacciones-y-fitness-functions.md` | - Configurar `settings.py` por variables de entorno (`DB_*`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `STATIC_ROOT`).<br>- Agregar `djangorestframework`, `psycopg2-binary`, `gunicorn`, `requests` a `requirements.txt` y actualizar `Dockerfile` (Gunicorn).<br>- Implementar API REST `/api/v1/` (DRF serializers + APIViews delegando exclusivamente a `*Service`) y `docs/api/openapi.yaml`.<br>- Corregir bugs: `DeleteView` (`form_valid()`), `EventoForm` (usar `DeporteService`), `Http404`, `@transaction.atomic` en `Services`, limpiar imports sin usar.<br>- Escribir suite completa en `eventos/tests.py` + *fitness function* en Python (script/test AST que falle si `views`/`serializers` importan `repositories`/`models` o saltan capas).<br>- Actualizar `ci.yml` quitando `continue-on-error: true` en `test` y corriendo la *fitness function*.<br>- Redactar ADR-0002 y ADR-0004 + revisar ADRs del Integrante 3. |
| **Integrante 3**<br>`feat/nivel-datos-pc3-infra` | **PC 3: Nivel de Datos PostgreSQL + Seguridad de Red + Infra** | `deploy/pc3-datos/**`<br>`docker-compose.local.yml`<br>`.dockerignore`<br>`.gitignore`<br>`scripts/**`<br>Limpieza de `venv/` en índice Git<br>`docs/adr/README.md`<br>`docs/adr/0005-postgresql-nivel-datos-dedicado.md`<br>`docs/adr/0006-cache-distribuida-y-observabilidad-entre-niveles.md` | - `deploy/pc3-datos/docker-compose.yml` con `postgres:15-alpine`, volumen `postgres_data`, `healthcheck` y script de inicialización/`pg_hba.conf` que permita **solo** `<IP_PC2>`.<br>- `docker-compose.local.yml` con 3 redes aisladas (`red_web`, `red_app`, `red_datos`) para probar el sistema completo en 1 máquina.<br>- `.dockerignore` completo y ajuste de `.gitignore` (quitar `venv/` de Git con `git rm -r --cached venv` y corregir regla `/static`).<br>- Scripts en `scripts/` para validar conectividad LAN, probar bloqueo PC 1 -> PC 3 y ejecutar *smoke tests* end-to-end.<br>- Redactar `docs/adr/README.md` (*Decision log* + Y-statements), ADR-0005 y ADR-0006 + revisar ADRs del Integrante 1. |

> **Regla de oro anti-conflictos**: ninguna rama modifica archivos asignados a otra rama. Si durante la integración se necesita un ajuste en `openapi.yaml` o `settings.py`, se solicita en el PR del dueño correspondiente.

---

## 6. Flujo de Trabajo con Git (Paso a Paso)

### Paso 0: Preparar `main` con el plan

> **Advertencia sobre el remoto**: actualmente `git remote -v` apunta a `https://github.com/ArquitecturaSoftwareXavicrip/NCapas.git`. Antes de hacer `git push`, confirmar que `origin` apunte al repositorio de trabajo del equipo (o actualizarlo con `git remote set-url origin <URL_DEL_EQUIPO>`).

```bash
git add AGENTS.md PLAN_TRABAJO.md
git commit -m "docs: agregar AGENTS.md y plan maestro de arquitectura en 3 PCs"
git push -u origin main
```

### Paso 1: Crear las 3 ramas desde `main`

Cada integrante parte del `main` actualizado:

```bash
git checkout main
git pull origin main

# Integrante 1:
git checkout -b feat/nivel-presentacion-pc1

# Integrante 2:
git checkout -b feat/nivel-negocio-pc2

# Integrante 3:
git checkout -b feat/nivel-datos-pc3-infra
```

### Paso 2: Desarrollo y revisión cruzada por Pull Request

- Cada integrante implementa sus entregables, ejecuta pruebas locales (`flake8`, `python manage.py test`) y sube su rama: `git push -u origin <rama>`.
- Antes de fusionar cada PR, se realiza **revisión cruzada de código y ADRs** aplicando las 7 preguntas de revisión (§7.3 del PDF) y verificando la rúbrica de 25 puntos.

### Paso 3: Fusión ordenada en `main` e integración final

1. Mergear `feat/nivel-datos-pc3-infra` -> `main` (deja listo `.dockerignore`, limpieza de `venv/`, PostgreSQL de PC 3 y `docker-compose.local.yml`).
2. Mergear `feat/nivel-negocio-pc2` -> `main` (habilita API `/api/v1/`, corrección de bugs, tests y *fitness functions* en CI).
3. Mergear `feat/nivel-presentacion-pc1` -> `main` (conecta la UI web + Nginx con `/api/v1/`).
4. En `main`, verificar:
   - Pipeline de GitHub Actions 100 % en verde (`lint`, `test` + *fitness functions*, `migrations`, `build`).
   - Prueba local integrada con `docker compose -f docker-compose.local.yml up --build`.
5. Los 3 integrantes ejecutan `git checkout main && git pull origin main` en sus respectivas computadoras para iniciar el despliegue físico.

---

## 7. Runbook de Despliegue Real en las 3 Computadoras (LAN + Docker)

### 7.1 Prerrequisitos de red y firewall

1. Conectar las 3 computadoras a la **misma red Wi-Fi o LAN** (evitar redes con *AP/client isolation* activo).
2. Instalar **Docker Desktop** (Windows/macOS) o **Docker Engine + Compose** (Linux) en las 3 PCs.
3. Obtener la IP privada de cada equipo (`ipconfig` en Windows PowerShell o `ip -4 addr` en Linux):
   - `<IP_PC1>` (Presentación)
   - `<IP_PC2>` (Negocio)
   - `<IP_PC3>` (Datos)
4. Reglas de firewall mínimas por computadora:
   - **PC 3**: permitir TCP `5432` **únicamente** desde `<IP_PC2>` (denegar desde `<IP_PC1>`).
   - **PC 2**: permitir TCP `8001` **únicamente** desde `<IP_PC1>`.
   - **PC 1**: permitir TCP `80` desde la red local para acceder desde navegadores.

### 7.2 Secuencia de arranque (orden estricto: PC 3 -> PC 2 -> PC 1)

1. **En PC 3 (Nivel de Datos)**:
   - Copiar `deploy/pc3-datos/.env.example` a `deploy/pc3-datos/.env` definiendo `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` y `ALLOWED_APP_IP=<IP_PC2>`.
   - Levantar el servicio:
     ```bash
     docker compose -f deploy/pc3-datos/docker-compose.yml up -d --build
     ```
   - Verificar salud:
     ```bash
     docker compose -f deploy/pc3-datos/docker-compose.yml exec db pg_isready -U eventos_user -d eventos_db
     ```

2. **En PC 2 (Nivel de Negocio)**:
   - Copiar `deploy/pc2-negocio/.env.example` a `deploy/pc2-negocio/.env` con `DB_HOST=<IP_PC3>`, `DB_PORT=5432`, credenciales iguales a PC 3, `ALLOWED_HOSTS=<IP_PC2>,localhost,127.0.0.1` y `ALLOWED_UI_IP=<IP_PC1>`.
   - Levantar y migrar:
     ```bash
     docker compose -f deploy/pc2-negocio/docker-compose.yml up -d --build
     docker compose -f deploy/pc2-negocio/docker-compose.yml exec api-negocio python manage.py migrate
     ```
   - Verificar conexión a PC 3: `curl http://<IP_PC2>:8001/api/v1/health/` (debe devolver `{"status": "ok", "database": "ok"}`).

3. **En PC 1 (Nivel de Presentación)**:
   - Copiar `deploy/pc1-presentacion/.env.example` a `deploy/pc1-presentacion/.env` con `BACKEND_API_URL=http://<IP_PC2>:8001/api/v1` y `ALLOWED_HOSTS=<IP_PC1>,localhost,127.0.0.1`.
   - Levantar Nginx + `web-ui`:
     ```bash
     docker compose -f deploy/pc1-presentacion/docker-compose.yml up -d --build
     ```
   - Abrir en navegador: `http://<IP_PC1>/`.

---

## 8. Matriz de Pruebas de Aceptación y Defensa

Antes de presentar el proyecto, ejecutar y documentar las siguientes evidencias:

| Prueba | Qué se ejecuta | Resultado esperado | Evidencia |
| :--- | :--- | :--- | :--- |
| **1. Flujo funcional completo** | Crear Deporte, Participante, Evento futuro; intentar Evento pasado; inscribir participante, intentar duplicado y desinscribir desde UI; filtrar futuros/pasados; intentar eliminar Deporte con eventos. | Todas las operaciones CRUD e inscripciones funcionan; Evento pasado, inscripción duplicada y borrado de Deporte con eventos son rechazados con mensaje claro. | Capturas de UI y código HTTP `400`/`409` en logs de PC 2. |
| **2. Autoridad de negocio en PC 2** | Enviar `POST` directo a `http://<IP_PC2>:8001/api/v1/eventos/` con fecha en el pasado (sin pasar por la UI de PC 1). | PC 2 rechaza con HTTP `400` sin insertar en PC 3 (`CS-005`). | Salida de `curl` / script de prueba. |
| **3. Aislamiento físico entre niveles** | Desde PC 1 intentar conectar a `<IP_PC3>:5432`; desde PC 2 conectar a `<IP_PC3>:5432`. | PC 1 -> PC 3 **bloqueado** (`Connection refused`/timeout); PC 2 -> PC 3 **exitoso** (`NC-001`). | Salida del script de verificación de red. |
| **4. Persistencia independiente** | Reiniciar contenedores de PC 1 y PC 2; recargar `http://<IP_PC1>/`. | Todos los deportes, eventos e inscripciones persisten intactos en el volumen `postgres_data` de PC 3. | Datos visibles tras el reinicio. |
| **5. Correlación de peticiones** | Realizar una petición desde navegador a PC 1 y revisar logs de Nginx (PC 1) y Gunicorn (PC 2). | El mismo `X-Request-ID` aparece en ambos niveles. | Fragmento de logs de PC 1 y PC 2. |
| **6. Gobernanza ADR y CI** | Ejecutar `flake8`, `makemigrations --check --dry-run`, `python manage.py test` y *fitness functions* en GitHub Actions. | Todos los checks de CI en verde (sin `continue-on-error` ocultando fallos) y 6 ADRs revisados según rúbrica de 25 puntos. | Enlace a ejecución verde de GitHub Actions y carpeta `docs/adr/`. |
