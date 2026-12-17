---
status: superseded by ADR-0002
date: 2025-12-16
decision-makers: Equipo inicial del proyecto
consulted: Docente de Arquitectura de Software (DSOF_4069)
informed: Integrantes del equipo (Julio, Jorge, David León)
---

# ADR-0001: Iniciar el Sistema de Eventos Deportivos como monolito Django en 3 capas lógicas con SQLite

> **Nota de ciclo de vida**: Esta decisión documenta la arquitectura original del repositorio al inicio del proyecto (`2025-12-16`). Se conserva inmutable para preservar el conocimiento arquitectónico (*por qué* se eligió inicialmente) y fue reemplazada por **ADR-0002** cuando el despliegue físico obligatorio en 3 computadoras superó los límites de un único proceso con SQLite.

## Contexto y problema

El proyecto educativo **Sistema de Eventos Deportivos** requería implementar rápidamente la gestión CRUD e inscripciones de `Deporte`, `Participante`, `Evento` y `EventoParticipante` siguiendo el patrón MVC y separación lógica en 3 capas (`Presentación -> Negocio -> Datos`). En la etapa inicial de clase, todo el sistema se ejecutaba en una sola máquina de desarrollo. La pregunta arquitectónica era: **¿cómo estructurar inicialmente la aplicación y su almacenamiento para validar las reglas de negocio con la menor complejidad operativa posible?**

- **Significancia arquitectónica (§1.2)**: cumple los criterios **Criterio 3 (Calidad de servicio en despliegue)**, **Criterio 5 (Impacto transversal en todas las capas y modelos)** y **Criterio 6 (FOAK para el repositorio base)**.
- **Reversibilidad (§1.7)**: **puerta de dos vías parcial** si se respetan las fronteras internas (`Views -> Services -> Repositories`), ya que permite extraer niveles físicos posteriormente, aunque acopla el ORM directamente a los formularios y vistas mientras conviven en el mismo proceso.

## Impulsores de la decisión (priorizados, ISO/IEC 25010:2023)

1. **Mantenibilidad / Analizabilidad (prioridad alta)**: separar claramente presentación, lógica de negocio y acceso a datos en módulos diferenciados (`views.py`, `services.py`, `repositories.py`) para fines didácticos.
2. **Adecuación funcional y rapidez de arranque (prioridad alta)**: poner en marcha las 4 entidades y sus validaciones de negocio en un entorno local sin requerir servicios externos de base de datos ni orquestación multi-nodo.
3. **Eficiencia operativa en desarrollo local (prioridad media)**: ejecutar el proyecto con un único comando (`python manage.py runserver`) y migraciones locales reproducibles.

## Opciones consideradas

1. **Monolito Django en 3 capas lógicas dentro de una sola aplicación (`eventos/`) con SQLite (`db.sqlite3`)**: vistas basadas en clases (SSR) invocando a `*Service` y `*Repository` en el mismo proceso Python.
2. **Monolito Django en 3 capas lógicas con PostgreSQL en contenedor separado desde el día 1**: misma estructura de código, pero exigiendo Docker y servidor PostgreSQL activo para cualquier prueba local.
3. **Separación física temprana en dos aplicaciones Django (Presentación + API REST) y PostgreSQL**: tres procesos independientes desde el arranque inicial.

## Resultado de la decisión

**Opción elegida: Opción 1 (Monolito Django en 3 capas lógicas con SQLite).**

- **Justificación**: satisface los impulsores de **Mantenibilidad** (separa `views.py`/`forms.py`, `services.py` y `repositories.py`) y **rapidez de arranque** con cero infraestructura externa. La **Opción 2** añadía fricción inicial de base de datos sin resolver todavía la separación física entre presentación y negocio; la **Opción 3** sobredimensionaba la primera iteración cuando las reglas de negocio y el modelo de datos aún se estaban definiendo.

### Consecuencias

- **Buena**: instalación inmediata en desarrollo (`migrate` + `runserver`) con un solo archivo de base de datos (`db.sqlite3`).
- **Buena**: la separación de clases `*Service` y `*Repository` dejó las reglas de negocio centralizadas para reutilizarlas después.
- **Mala**: SQLite y los `ModelForm` acoplaron físicamente las 3 capas al mismo host, impidiendo desplegar Presentación, Negocio y Datos en 3 computadoras distintas.
- **Mala**: en `eventos/forms.py` (`EventoForm.__init__`) y `eventos/views.py` (`DetailView` / `DeleteView`) quedaron acoplamientos directos al ORM y bugs latentes en Django 4.2.
- **Neutra**: **nivel de confianza alto** para entorno monousuario educativo; **condición de revisión**: reabrir la decisión en cuanto el sistema deba desplegarse físicamente en 3 nodos independientes (condición activada y resuelta en **ADR-0002**).

## Confirmación y trazabilidad

- **Confirmación (histórica)**: `python manage.py check` y `python manage.py makemigrations --check --dry-run` ejecutados en CI sobre la rama inicial; ausencia de consultas SQL directas en templates.
- **Vistas 4+1 afectadas**: Vista de desarrollo (módulos de la app `eventos/`), Vista física (nodo único local).
- **ADR relacionados**: reemplazado por **ADR-0002** (*Despliegue físico en 3 computadoras con Docker*).

## Pros y contras de las opciones

- **Opción 1 (Monolito + SQLite)** — *Bueno*: mínima fricción inicial y despliegue en un solo comando. *Malo*: imposible distribuir las capas en 3 computadoras ni soportar escrituras concurrentes remotas.
- **Opción 2 (Monolito + PostgreSQL)** — *Bueno*: motor relacional robusto para concurrencia. *Malo*: sigue acoplando Presentación y Negocio en un único servidor físico.
- **Opción 3 (3 niveles físicos desde el inicio)** — *Bueno*: aislamiento físico inmediato. *Malo*: duplica la sobrecarga de contrato e infraestructura antes de estabilizar el dominio.

## Más información

- **Resumen en Y-statement**: En el contexto de la entrega inicial del Sistema de Eventos Deportivos, frente a la necesidad de demostrar separación lógica en 3 capas con arranque inmediato en una sola máquina, decidimos construir un monolito Django en 3 capas lógicas sobre SQLite y descartamos PostgreSQL y la separación física en 3 nodos desde el inicio, para lograr simplicidad operativa y rapidez de entrega, aceptando que las 3 capas quedaran acopladas a un único proceso y servidor físico.
- **Motivo del reemplazo**: el requerimiento de desplegar físicamente cada capa en una computadora distinta de la LAN (PC 1 Presentación, PC 2 Negocio, PC 3 Datos) invalidó SQLite y el monolito único. Ver **ADR-0002**.
- **Revisión y uso de IA**: ADR redactado por Julio (Integrante 1) como registro retrospectivo fiel al estado inicial del repositorio; pendiente de revisión cruzada por David León (Integrante 3). Se utilizó un asistente de IA como apoyo de redacción estructurada bajo plantilla MADR 4.0.0; el contenido técnico y las decisiones fueron verificados y asumidos por el equipo.
