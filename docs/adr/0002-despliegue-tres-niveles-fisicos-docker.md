---
status: accepted
date: 2026-12-17
decision-makers:
  - Integrante 2 (Capa de Negocio / PC 2)
  - Integrante 1 (Capa de Presentación / PC 1)
  - Integrante 3 (Capa de Datos e Infraestructura / PC 3)
consulted:
  - Docente de Arquitectura de Software (DSOF_4069)
informed:
  - Equipo completo de desarrollo (3 nodos)
supersedes: ADR-0001
---

# ADR-0002: Despliegue en 3 niveles físicos aislados con Docker sobre LAN

## Contexto y planteamiento del problema

El Sistema de Eventos Deportivos inició como un monolito Django con SQLite embebido en un único nodo (documentado en `ADR-0001`). Para la entrega distribuida del curso se requiere que cada uno de los 3 integrantes opere físicamente una capa del estilo arquitectónico N-Capas en su propia computadora dentro de una red local (`LAN / Wi-Fi`), con despliegue reproducible en Docker y aislamiento estricto entre la capa de presentación y la base de datos.

**Significancia arquitectónica (criterios de Zimmermann)**:
- **Estructura y topología del sistema**: transforma un despliegue monolítico de 1 proceso en 3 niveles físicos independientes (`PC 1 -> PC 2 -> PC 3`).
- **Afectación a atributos de calidad críticos**: impacta directamente en seguridad (aislamiento de red), mantenibilidad (despliegue independiente por capa) y desempeño (latencia de red LAN).
- **Costo de reversión**: **puerta de 2 vías moderadamente costosa**; volver a un monolito requeriría reacoplar las llamadas HTTP de `presentacion/` al ORM local, aunque el contrato de servicios internos en `eventos/` se preserva.

## Drivers de decisión (ISO/IEC 25010:2023)

1. **Seguridad (Confidencialidad y Control de Acceso)**: el nodo de presentación expuesto a usuarios finales (PC 1) no debe poseer credenciales ni conectividad directa hacia PostgreSQL (PC 3).
2. **Compatibilidad / Interoperabilidad**: los 3 equipos físicos (con posibles diferencias de sistema operativo) deben ejecutar exactamente el mismo entorno de ejecución.
3. **Mantenibilidad (Modularidad y Analizabilidad)**: cada integrante debe poder construir, probar y desplegar su nivel sin bloquear ni generar conflictos de código sobre los otros dos niveles.
4. **Eficiencia de desempeño (Comportamiento temporal)**: la comunicación entre PC 1, PC 2 y PC 3 por HTTP/REST y TCP sobre LAN debe mantener tiempos de respuesta interactivos (< 300 ms p95 en red local).

## Opciones consideradas

1. **Opción 1: Monolito replicado en 3 PCs con balanceador de carga** — Ejecutar la aplicación Django completa (UI + Negocio) en 2 o 3 PCs apuntando todas directamente a SQLite o PostgreSQL compartida.
2. **Opción 2: Arquitectura de 3 niveles físicos en Docker sobre LAN (`PC 1 -> PC 2 -> PC 3`)** — Separar físicamente PC 1 (`nginx` + `web-ui` stateless), PC 2 (`api-negocio` Django + DRF + Gunicorn en puerto `8001`) y PC 3 (`postgres:15-alpine` en puerto `5432`), permitiendo tráfico únicamente entre niveles adyacentes.
3. **Opción 3: Despliegue en clúster Kubernetes multipropósito con malla de servicios** — Orquestar los 3 niveles mediante `k3s`/Kubernetes entre las 3 laptops con Ingress y Service Mesh.

## Resultado de la decisión

Se elige la **Opción 2: Arquitectura de 3 niveles físicos en Docker sobre LAN (`PC 1 -> PC 2 -> PC 3`)**, reemplazando el despliegue monolítico documentado en `ADR-0001`.

### Justificación

- Frente al **driver de Seguridad**, la Opción 2 elimina por diseño cualquier acceso directo desde PC 1 hacia PC 3 (PC 1 no incluye driver `psycopg2` ni variables `DB_*`, y PC 3 restringe `5432` exclusivamente a `<IP_PC2>`), lo cual la Opción 1 incumple al replicar acceso a BD en nodos web.
- Frente al **driver de Compatibilidad y Mantenibilidad**, Docker + `docker compose` por nivel (`deploy/pc1-presentacion/`, `deploy/pc2-negocio/`, `deploy/pc3-datos/`) garantiza paridad entre Windows/Linux/macOS sin la complejidad operativa ni sobrecarga de recursos que introduce la Opción 3 (Kubernetes) para 3 nodos fijos en LAN.
- Frente al **driver de Desempeño**, el uso de Gunicorn WSGI en PC 2 y Nginx como proxy inverso de estáticos en PC 1 evita el cuello de botella del servidor de desarrollo `runserver`.

### Consecuencias

- **Positivas**:
  - Aislamiento físico demostrable entre presentación, negocio y datos (`NC-001`).
  - Despliegue y reinicio independiente de PC 1 y PC 2 sin pérdida de estado, ya que la persistencia reside en `postgres_data` en PC 3.
  - Trabajo paralelo de los 3 integrantes con propiedad exclusiva de archivos por rama Git.
- **Negativas**:
  - Introduce un salto de red HTTP adicional (`PC 1 -> PC 2`), aumentando ligeramente la latencia respecto al monolito en memoria y obligando a manejar timeouts o caídas (`503`) en PC 1.
  - Requiere configuración coordinada de IPs privadas y reglas de firewall en la misma LAN antes de la demostración.
- **Neutras**:
  - Exige mantener sincronizado el contrato OpenAPI (`docs/api/openapi.yaml`) entre PC 1 y PC 2 cuando cambie un recurso (por ejemplo, al incorporar `Equipo`).

## Confirmación

- **Verificación automatizada en CI y pruebas**: ejecución de `python manage.py check`, `python manage.py test` y construcción de la imagen `Dockerfile` en `.github/workflows/ci.yml`.
- **Verificación en red / Docker**:
  1. `GET http://<IP_PC2>:8001/api/v1/health/` responde HTTP `200` `{"status": "ok", "database": "ok"}`.
  2. Desde PC 1, un intento de conexión TCP a `<IP_PC3>:5432` es rechazado, mientras que desde PC 2 es exitoso.
  3. Tras reiniciar los contenedores de PC 1 y PC 2, los registros persisten intactos en PC 3.

## Vistas arquitectónicas afectadas (4+1)

- **Vista Lógica**: separación explícita entre interfaz web (`presentacion/`), API/lógica de negocio (`eventos/`) y persistencia relacional.
- **Vista de Desarrollo**: división en carpetas y despliegues independientes (`deploy/pc1-presentacion/`, `deploy/pc2-negocio/`, `deploy/pc3-datos/`).
- **Vista de Procesos**: comunicación síncrona HTTP/REST con correlación `X-Request-ID` entre `nginx -> web-ui -> api-negocio -> postgres`.
- **Vista Física**: asignación 1 a 1 de cada nivel a una computadora física distinta en la LAN.

## Más información

- **Y-statement**: *En el contexto del Sistema de Eventos Deportivos distribuido en 3 computadoras de una LAN, enfrentando el requisito de aislar la capa de presentación de la base de datos y desplegar cada capa por un integrante distinto en Docker, decidimos adoptar una topología de 3 niveles físicos (`PC 1 Nginx+UI -> PC 2 API Django/Gunicorn -> PC 3 PostgreSQL 15`) y descartar tanto el monolito replicado como Kubernetes, para lograr aislamiento de red, despliegue reproducible y trabajo paralelo sin conflictos, aceptando mayor latencia por salto HTTP y la necesidad de configurar firewall/IPs en LAN.*
- **Nivel de confianza**: **Alto** (patrón estándar de 3 niveles físicos validado con `docker-compose.local.yml` antes del despliegue en LAN).
- **ADRs relacionados**: reemplaza `ADR-0001`; complementado por `ADR-0003` (contrato REST), `ADR-0004` (capas cerradas en PC 2) y `ADR-0005` (PostgreSQL en PC 3).
- **Condición de revisión**: revisar este ADR si el sistema pasa de 3 nodos fijos en LAN a despliegue elástico en la nube o requiere réplicas de lectura.
- **Revisión cruzada**: pendiente de revisión por Integrante 1 (`feat/nivel-presentacion-pc1`) en Pull Request hacia `main`.
- **Declaración de uso de IA**: redactado con apoyo de asistente de IA generativa para estructuración MADR 4.0.0; las decisiones técnicas, topología, puertos y criterios de verificación fueron validados por el equipo sobre el repositorio del proyecto.
