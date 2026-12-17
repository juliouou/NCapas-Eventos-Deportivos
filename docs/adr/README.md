# Registro de decisiones de arquitectura (ADR)

Formato: [MADR 4.0.0](https://adr.github.io/madr/). Un ADR aceptado no se reescribe: si la decisión cambia, se crea otro que lo reemplaza.

| ADR | Decisión | Estado | Responsable |
| :--- | :--- | :--- | :--- |
| 0001 | Monolito Django con SQLite (situación inicial) | Por redactar; quedará reemplazado por el 0002 | Integrante 1 |
| 0002 | Despliegue en tres niveles físicos con Docker | Por redactar | Integrante 2 |
| 0003 | Contrato REST y validación autoritativa en PC 2 | Por redactar | Integrante 1 |
| 0004 | Capas cerradas, transacciones y *fitness functions* | Por redactar | Integrante 2 |
| [0005](0005-postgresql-nivel-datos-dedicado.md) | PostgreSQL 15 en un nodo de datos dedicado | `proposed`, pasa a `accepted` tras la revisión cruzada | Integrante 3 |
| [0006](0006-cache-distribuida-y-observabilidad-entre-niveles.md) | Caché y trazas solo si la latencia lo exige | `proposed` | Integrante 3 |

## Resumen en Y-statements

* **ADR-0005:** En el contexto del despliegue en tres computadoras, ante la necesidad de que solo el nivel de negocio acceda a los datos, decidimos usar PostgreSQL 15 en un nodo dedicado y descartamos MySQL 8 y SQLite compartido, para lograr aislamiento y persistencia verificables, aceptando un punto único de fallo y mayor latencia.
* **ADR-0006:** En el contexto de tres niveles conectados por red, ante la posible latencia de lecturas repetidas, proponemos medir primero y agregar Redis y OpenTelemetry solo si el p95 supera 500 ms, y descartamos agregarlos desde ahora o limitarnos a optimizar PostgreSQL, para evitar complejidad sin justificación, aceptando que la solución no estará lista de inmediato.

Los Y-statements de los ADR 0001 a 0004 se agregan cuando sus responsables los redacten.
