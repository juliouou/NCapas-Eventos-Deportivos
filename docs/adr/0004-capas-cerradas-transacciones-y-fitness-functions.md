---
status: accepted
date: 2026-12-17
decision-makers:
  - Integrante 2 (Capa de Negocio / PC 2)
  - Integrante 1 (Capa de Presentación / PC 1)
consulted:
  - Integrante 3 (Capa de Datos / PC 3)
informed:
  - Equipo completo de desarrollo
---

# ADR-0004: Capas cerradas, fronteras transaccionales y fitness functions en PC 2

## Contexto y planteamiento del problema

Al auditar el código base de `eventos/` en PC 2 se detectaron acoplamientos y errores que rompían la arquitectura N-Capas:
1. `EventoForm.__init__` consultaba `Deporte.objects.all()` directamente desde la capa de presentación sin pasar por `DeporteService`.
2. `DeporteDeleteView`, `ParticipanteDeleteView` y `EventoDeleteView` sobrescribían `delete()` en lugar de `form_valid()` (obsoleto en Django 4.2), omitiendo `DeporteService.eliminar()` y permitiendo borrar deportes con eventos asociados.
3. `DetailView.get_object()` devolvía `None` en lugar de `Http404`, y los métodos de escritura en `services.py` carecían de frontera transaccional explícita (`@transaction.atomic`).
4. Con la incorporación de la API REST (`/api/v1/`) y de nuevas entidades como `Equipo` (`GuiaEstudiante.md`), existe el riesgo de que `serializers.py` o `api_views.py` accedan directamente al ORM (`models.py`) o a `repositories.py` saltando la capa de negocio.

**Significancia arquitectónica (criterios de Zimmermann)**:
- **Integridad estructural interna**: protege el principio de capas cerradas (`Presentación/API -> Services -> Repositories -> Models`) en el nodo de negocio.
- **Consistencia de datos**: define dónde inician y confirman/revierten las transacciones sobre PostgreSQL (PC 3).
- **Costo de reversión**: **puerta de 2 vías de bajo costo**; las reglas de importación y decoradores transaccionales están localizados en `eventos/`.

## Drivers de decisión (ISO/IEC 25010:2023)

1. **Mantenibilidad (Modularidad y Capacidad de prueba)**: evitar fugas de reglas de negocio hacia vistas/serializadores y permitir pruebas unitarias sobre `Services`.
2. **Fiabilidad (Integridad de datos / Tolerancia a fallos)**: garantizar atomicidad (`commit`/`rollback`) en operaciones de creación, actualización, eliminación e inscripción.
3. **Analizabilidad / Gobernanza continua**: detectar automáticamente en cada PR si un cambio viola el flujo estricto entre capas sin depender únicamente de revisiones manuales.

## Opciones consideradas

1. **Opción 1: Capas abiertas con `ModelSerializer` / ORM directo y revisión manual en PR** — Usar `rest_framework.serializers.ModelSerializer` conectado directamente a modelos en `api_views.py` y delegar solo casos complejos a `services.py`, confiando en revisión humana.
2. **Opción 2: Capas cerradas estrictas, `@transaction.atomic` en `Services` y fitness function AST en CI** — Usar `serializers.Serializer` desacoplado de modelos, prohibir importaciones de `models`/`repositories`/`django.db` desde `views.py`/`api_views.py`/`serializers.py`, aplicar `@transaction.atomic` en cada método de escritura de `*Service`, y validar estas reglas mediante una *fitness function* AST (`eventos/fitness.py`) bloqueante en CI.

## Resultado de la decisión

Se adopta la **Opción 2: Capas cerradas estrictas, `@transaction.atomic` en `Services` y fitness function AST en CI**.

### Justificación

- Frente a **Mantenibilidad**, usar `serializers.Serializer` en lugar de `ModelSerializer` evita que la capa de exposición HTTP importe `eventos.models`, garantizando que tanto las vistas HTML como los endpoints REST (`/api/v1/`) pasen obligatoriamente por `DeporteService`, `ParticipanteService`, `EventoService`, `EquipoService` y `SistemaService`.
- Frente a **Fiabilidad**, decorar con `@transaction.atomic` todos los métodos de escritura en `services.py` establece la frontera transaccional en la capa de negocio (`CAP-002`), evitando escrituras parciales ante fallos de validación o integridad en PC 3.
- Frente a **Gobernanza continua**, la *fitness function* basada en el módulo estándar `ast` de Python (`python -m eventos.fitness`) convierte la regla arquitectónica en una verificación automática y repetible dentro de `.github/workflows/ci.yml` (sin `continue-on-error: true` ocultando fallos).

### Consecuencias

- **Positivas**:
  - Cero atajos hacia el ORM desde `views.py`, `api_views.py`, `serializers.py` o `forms.py` (verificado en cada commit).
  - Corrige de raíz el bug de `DeleteView` (`form_valid()`) y asegura HTTP `404`/`409`/`400` consistentes.
  - Facilita añadir nuevas entidades (como `Equipo` de `GuiaEstudiante.md`) siguiendo una plantilla uniforme y verificable.
- **Negativas**:
  - Mayor código declarativo en `eventos/serializers.py` al definir campos explícitamente en `Serializer` en lugar de inferirlos automáticamente con `ModelSerializer`.
  - Si un desarrollador necesita un nuevo dato de relación en API o UI, debe exponerlo primero en `Repository` y `Service`.
- **Neutras**:
  - `forms.py` conserva `ModelForm` por compatibilidad con las vistas HTML de Django, pero la *fitness function* prohíbe explícitamente llamadas directas a `.objects` dentro de `forms.py`.

## Confirmación

- **Fitness function automatizada**: ejecutar `python -m eventos.fitness` (debe retornar código `0` sin violaciones).
- **Suite de pruebas**: ejecutar `python manage.py test --verbosity=2`, incluyendo `FitnessFunctionTests.test_capas_cerradas_sin_violaciones`, pruebas de `@transaction.atomic` y reglas de negocio de `Deporte`, `Participante`, `Evento`, `Equipo` e inscripciones.
- **Pipeline de CI**: el job `test` en `.github/workflows/ci.yml` falla inmediatamente si `eventos/fitness.py` o cualquier prueba unitaria/integración falla.

## Vistas arquitectónicas afectadas (4+1)

- **Vista Lógica**: formaliza las interfaces entre Presentación/API, Servicios de Negocio y Repositorios de Datos.
- **Vista de Desarrollo**: separa `serializers.py`, `api_views.py`, `services.py`, `repositories.py`, `exceptions.py` y `fitness.py` dentro de `eventos/`.
- **Vista de Procesos**: delimita la duración de cada transacción SQL en el método `@transaction.atomic` del servicio correspondiente.

## Más información

- **Y-statement**: *En el contexto del backend de negocio Django/DRF en PC 2 (`eventos/`), enfrentando el riesgo de degradación arquitectónica hacia el ORM directo y la falta de fronteras transaccionales, decidimos imponer capas cerradas con `Serializer` desacoplado, `@transaction.atomic` en `Services` y una fitness function AST ejecutada en CI, descartando el uso de `ModelSerializer` con acceso directo a modelos y revisiones solo manuales, para preservar la separabilidad, atomicidad y testabilidad del dominio, aceptando mayor verbosidad en los serializadores.*
- **Nivel de confianza**: **Alto** (reglas verificables determinísticamente por análisis estático AST y pruebas automatizadas).
- **ADRs relacionados**: complementa `ADR-0002` (topología en 3 niveles) y `ADR-0003` (validación autoritativa en PC 2).
- **Condición de revisión**: revisar si se introduce CQRS o consultas analíticas complejas que justifiquen proyecciones de lectura dedicadas fuera del patrón `Repository` actual.
- **Revisión cruzada**: pendiente de revisión por Integrante 3 (`feat/nivel-datos-pc3-infra`) en Pull Request hacia `main`.
- **Declaración de uso de IA**: redactado con apoyo de asistente de IA generativa; las reglas AST, excepciones de dominio y pruebas fueron implementadas y verificadas directamente en el código del repositorio.
