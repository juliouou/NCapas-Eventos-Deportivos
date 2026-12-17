---
status: accepted
date: 2026-12-17
decision-makers: Julio (Integrante 1), Jorge (Integrante 2), David León (Integrante 3)
consulted: Equipo completo de desarrollo (revisión de contrato /api/v1/)
informed: Docente de Arquitectura de Software (DSOF_4069)
---

# ADR-0003: Contrato REST OpenAPI entre PC 1 y PC 2, UI sin estado y validación autoritativa en el servidor de negocio

## Contexto y problema

Al separar físicamente la **Capa de Presentación (PC 1)** de la **Capa de Lógica de Negocio (PC 2)** (ver **ADR-0002**), el navegador ya no interactúa con el mismo proceso que contiene los modelos ORM ni los servicios. Además, la interfaz web original omitía la inscripción/desinscripción de participantes y los filtros de eventos, y `DeleteView` omitía la validación de servicio al eliminar un deporte con eventos. Se plantean dos preguntas acopladas: **¿mediante qué contrato y protocolo se comunican PC 1 y PC 2 sin acoplar la UI a la base de datos, y dónde reside la autoridad sobre las reglas de negocio y el estado de sesión?**

- **Significancia arquitectónica (§1.2)**: cumple los criterios **Criterio 3 (Calidad de servicio en red LAN)**, **Criterio 4 (Frontera de integración entre dos nodos físicos)** y **Criterio 5 (Impacto transversal en todas las vistas, formularios y endpoints)**.
- **Reversibilidad (§1.7)**: **puerta de una vía de costo medio-alto**, porque cambiar el protocolo o el contrato JSON entre PC 1 y PC 2 obliga a modificar ambos nodos y su despliegue Docker coordinado.

## Impulsores de la decisión (priorizados, ISO/IEC 25010:2023)

1. **Integridad y Adecuación funcional (prioridad crítica — `CS-005`)**: ninguna petición —venga de la UI en PC 1 o de un cliente directo contra PC 2— puede saltarse reglas de negocio (fechas en el pasado, email único, no eliminar deporte con eventos, no duplicar inscripciones ni inscribir en eventos pasados). *Escenario*: si un cliente envía `POST /api/v1/eventos/` directo a PC 2 con fecha pasada, PC 2 responde HTTP `400` y no persiste en PC 3.
2. **Mantenibilidad / Modularidad (prioridad alta — `NC-001`)**: PC 1 no debe tener drivers (`psycopg2`, `sqlite3`), credenciales de PostgreSQL ni dependencias de `eventos.models`; toda comunicación pasa por `/api/v1/`.
3. **Compatibilidad e Interoperabilidad (prioridad alta — `CS-002`)**: contrato HTTP/JSON estable y explícito (`/api/v1/`) que permita a PC 1 y PC 2 desarrollarse en paralelo en ramas separadas.
4. **Capacidad de interacción y Escalabilidad horizontal de la UI (prioridad media — `CS-004`)**: mostrar retroalimentación rápida de formato en formularios y evitar estado de sesión en servidor de PC 1 (sin BD en PC 1).

## Opciones consideradas

1. **Contrato REST sobre HTTP/JSON (`/api/v1/`) con PC 2 como autoridad de validación + UI Django SSR sin estado (`signed_cookies`) en PC 1**: PC 1 usa `forms.Form` para validación sintáctica/UX y un cliente HTTP (`ApiClient`) hacia PC 2; las sesiones/mensajes Flash viven en cookies firmadas.
2. **RPC interno con gRPC + Protocol Buffers entre PC 1 y PC 2**: comunicación binaria fuertemente tipada sobre HTTP/2 entre ambos nodos Django.
3. **Conexión directa a PostgreSQL desde PC 1 para lecturas y validación solo en formularios de PC 1**: PC 1 consulta SQLite/PostgreSQL directamente para listados y valida reglas en `forms.py`.

## Resultado de la decisión

**Opción elegida: Opción 1 (REST HTTP/JSON `/api/v1/` + UI SSR sin estado con `signed_cookies` + PC 2 autoritativo).**

- **Justificación**:
  - Cumple la **Integridad (`CS-005`)**: PC 2 valida siempre formato y todas las reglas de negocio dentro de `*Service` antes de persistir, devolviendo errores estructurados (`{"detail": ..., "errors": {...}}`) con códigos `400`/`404`/`409`, mientras PC 1 realiza únicamente validación sintáctica con `forms.Form` para mejorar la UX.
  - Cumple el **aislamiento modular (`NC-001`)**: PC 1 opera con `DATABASES = {}`, `SESSION_ENGINE = 'django.contrib.sessions.backends.signed_cookies'` y `CookieStorage` para `django.contrib.messages`, eliminando cualquier dependencia de base de datos.
  - Cumple la **Interoperabilidad (`CS-002`)**: REST/JSON sobre HTTP es inspeccionable con `curl`/navegador, funciona directamente detrás de Nginx con propagación de `X-Request-ID` y permitió definir el contrato antes de implementar las ramas en paralelo.
  - La **Opción 2 (gRPC)** añade compilación de `.proto`, gestión de stubs y mayor complejidad operativa para un CRUD académico sobre LAN sin requisitos de ultra-baja latencia binaria. La **Opción 3** viola el aislamiento físico de **ADR-0002**, expone PC 3 a PC 1 y reproduce la vulnerabilidad de reglas omitidas ante llamadas directas.

### Consecuencias

- **Buena**: PC 1 es completamente intercambiable y sin estado (`DATABASES = {}`), sin riesgo de fuga de credenciales de PostgreSQL.
- **Buena**: PC 2 protege las invariantes de negocio incluso frente a peticiones directas (`curl` o futuros clientes móviles/SPA).
- **Buena**: habilita trazabilidad de extremo a extremo mediante la cabecera `X-Request-ID` desde Nginx (PC 1) hasta Gunicorn (PC 2).
- **Mala**: cada petición de PC 1 hacia PC 2 incurre en un salto de red HTTP/JSON en la LAN (latencia adicional de serialización y red frente a llamadas en memoria).
- **Mala**: algunas validaciones sintácticas (como obligatoriedad o longitud de campos) se declaran tanto en `presentacion/web/forms.py` como en los serializers/servicios de PC 2, requiriendo mantener sincronizado el contrato `/api/v1/`.
- **Neutra**: **nivel de confianza alto** (estándar consolidado en arquitecturas web en 3 niveles); **condición de revisión**: revisar el protocolo interno (por ejemplo hacia gRPC o caché en PC 1 según **ADR-0006**) si la latencia p95 entre PC 1 y PC 2 supera los `300 ms` en red local o se incorporan flujos de alto volumen.

## Confirmación y trazabilidad

- **Fitness function automatizada en CI** (`presentacion/web/tests.py` -> `ArquitecturaPresentacionFitnessTest`):
  - Recorre el AST de todos los archivos `.py` bajo `presentacion/` y falla si detecta imports de `psycopg2`, `psycopg`, `sqlite3`, `django.db`, `eventos.models`, `eventos.repositories` o `eventos.services`.
  - Verifica que `settings.DATABASES` no configure ningún motor real de base de datos (`dummy` / `{}`), `SESSION_ENGINE == 'django.contrib.sessions.backends.signed_cookies'` y que ningún formulario hereda de `ModelForm`.
- **Pruebas unitarias y funcionales** (`presentacion/web/tests.py` -> `ApiClientTests`, `PresentacionVistasTests`): verifican propagación de `X-Request-ID`, manejo de errores HTTP `400`/`404`/`409`/`503`, filtros de eventos e inscripciones/desinscripciones desde la UI.
- **Prueba de cliente hostil en defensa**: enviar `POST http://<IP_PC2>:8001/api/v1/eventos/` con fecha en el pasado y comprobar rechazo HTTP `400` sin registro en PC 3.
- **Vistas 4+1 afectadas**: Vista lógica (separación de formularios sintácticos y cliente REST), Vista de procesos (flujo HTTP síncrono `Navegador -> Nginx -> web-ui -> api-negocio`), Vista de desarrollo (carpeta independiente `presentacion/`).
- **ADR relacionados**: complementa **ADR-0002** (topología física en 3 PCs), **ADR-0004** (capas cerradas y transacciones en PC 2) y **ADR-0006** (`proposed`, caché y observabilidad avanzada).

## Pros y contras de las opciones

- **Opción 1 (REST HTTP/JSON + UI stateless + PC 2 autoritativo)** — *Bueno*: desacoplamiento total de BD en PC 1, integridad garantizada en PC 2, depuración simple en LAN. *Malo*: latencia de salto HTTP y duplicación controlada de validaciones sintácticas.
- **Opción 2 (gRPC interno)** — *Bueno*: contrato binario estricto y menor tamaño de carga. *Malo*: mayor curva de configuración en Docker/Django y depuración menos directa para la defensa.
- **Opción 3 (Lectura directa a BD desde PC 1)** — *Bueno*: evita diseñar endpoints de lectura. *Malo*: rompe el aislamiento de 3 niveles físicos y duplica reglas de negocio.

## Más información

- **Resumen en Y-statement**: En el contexto de la separación física entre Presentación (PC 1) y Negocio (PC 2), frente a la necesidad de proteger las reglas de negocio ante cualquier cliente y mantener PC 1 sin acceso a PostgreSQL, decidimos comunicar PC 1 y PC 2 mediante una API REST HTTP/JSON (`/api/v1/`) con UI sin estado (`signed_cookies`) y autoridad de validación en PC 2, descartando gRPC y acceso directo a la base de datos desde PC 1, para lograr integridad, aislamiento físico y desarrollo paralelo, aceptando la latencia de red HTTP entre niveles y mantener validaciones sintácticas en ambos extremos.
- **Revisión cruzada y uso de IA**: ADR redactado por Julio (Integrante 1). Pendiente de revisión cruzada en Pull Request por David León (Integrante 3) y Jorge (Integrante 2) aplicando la lista de revisión de 7 preguntas (§7.3). Se empleó asistencia de IA para estructurar el borrador bajo MADR 4.0.0; las decisiones, pruebas y verificación en código fueron validadas por el equipo.
