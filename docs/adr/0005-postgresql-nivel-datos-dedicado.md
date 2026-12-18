---
status: accepted
date: 2026-12-17
decision-makers: Integrante 3 (David León - nivel de datos)
consulted: Integrante 1 (Julio) e Integrante 2 (Jorge) — revisado en integración
informed: Equipo completo y docente de Arquitectura de Software (DSOF_4069)
---

# Usar PostgreSQL 15 en un nodo de datos dedicado

## Contexto y planteamiento del problema

El sistema guarda sus datos en SQLite, un archivo dentro de la misma máquina que ejecuta Django. El objetivo es desplegar tres niveles en tres computadoras (ADR-0002), con los datos en PC 3 y la lógica de negocio en PC 2.

¿Qué motor de base de datos permite que PC 2 use los datos de PC 3 por la red, sin que PC 1 pueda llegar a ellos?

La decisión es significativa porque afecta a más de un nivel y condiciona la seguridad del despliegue. Es una puerta de dos vías mientras no haya datos reales: el acceso pasa por el ORM de Django y se puede cambiar de motor. Se vuelve más costosa de revertir cuando existan datos que migrar.

## Factores de decisión

En orden de prioridad, según ISO/IEC 25010:2023:

1. **Seguridad (confidencialidad):** si PC 1 intenta conectarse a la base, debe ser rechazada.
2. **Fiabilidad (recuperabilidad):** si se reinicia o recrea el contenedor, los datos deben conservarse.
3. **Fiabilidad (integridad ante concurrencia):** dos peticiones simultáneas no deben crear emails o inscripciones duplicadas.
4. **Mantenibilidad:** el cambio no debe obligar a reescribir los modelos ni los repositorios.

## Opciones consideradas

* PostgreSQL 15 en un contenedor en PC 3
* MySQL 8 en un contenedor en PC 3
* Mantener SQLite y compartir el archivo por la red

## Resultado de la decisión

Opción elegida: **PostgreSQL 15 en un contenedor en PC 3**, porque cumple los cuatro factores y permite filtrar por IP, base y usuario en un solo archivo (`pg_hba.conf`) que se puede versionar y probar.

### Consecuencias

* Bueno, porque PC 1 queda fuera de la base aunque conozca la contraseña.
* Bueno, porque las restricciones `UNIQUE` y `FOREIGN KEY` protegen los datos aunque falle una validación en la aplicación.
* Malo, porque PC 3 es un punto único de fallo: si se apaga, el sistema deja de funcionar.
* Malo, porque cada consulta cruza la red y es más lenta que leer un archivo local.
* Malo, porque con Docker Desktop el filtro por IP puede no distinguir a PC 1 de PC 2, y entonces depende del firewall del sistema.
* Neutro, porque PC 2 debe agregar el controlador `psycopg2-binary` y leer la conexión de variables de entorno.

### Confirmación

* `python3 scripts/verificar_red.py local` comprueba el aislamiento en una sola PC.
* `python3 scripts/verificar_red.py lan` se ejecuta en PC 1 (debe quedar bloqueada) y en PC 2 (debe tener acceso).
* Reiniciar los contenedores y comprobar que los datos siguen.

**Estado de la confirmación:** el aislamiento, el rechazo por IP y la persistencia se probaron con contenedores en una sola máquina, usando PostgreSQL 16. Falta repetirlo con la imagen `postgres:15-alpine` y entre las tres computadoras.

## Pros y contras de las opciones

### PostgreSQL 15 en PC 3

* Bueno, porque `pg_hba.conf` filtra por IP, base y usuario.
* Bueno, porque Django lo soporta oficialmente y las migraciones actuales se aplican sin cambios.
* Malo, porque agrega un servicio que hay que configurar y vigilar.

### MySQL 8 en PC 3

* Bueno, porque también funciona por red y Django lo soporta.
* Bueno, porque permite limitar usuarios por IP de origen (`usuario@ip`).
* Malo, porque esa restricción vive dentro de la base y no en un archivo versionable.
* Malo, porque sus sentencias DDL no son transaccionales: una migración que falla puede quedar a medias.

### SQLite compartido por la red

* Bueno, porque no requiere cambios en el código.
* Malo, porque el bloqueo de archivos no es fiable en muchos sistemas de archivos de red y puede corromper los datos.
* Malo, porque no tiene usuarios ni control de acceso propio.

## Más información

**Y-statement:** En el contexto del despliegue en tres computadoras, ante la necesidad de que solo el nivel de negocio acceda a los datos, decidimos usar PostgreSQL 15 en un nodo dedicado y descartamos MySQL 8 y SQLite compartido, para lograr aislamiento y persistencia verificables, aceptando un punto único de fallo y mayor latencia.

* **Confianza:** media. Subirá cuando se pruebe en las tres computadoras.
* **Vistas 4+1 afectadas:** física y de desarrollo.
* **ADRs relacionados:** depende del ADR-0002. El ADR-0006 propone una caché delante de esta base.
* **Revisar si:** PC 3 no puede usar Linux y el firewall no logra separar a PC 1 de PC 2.
* **Uso de IA:** se usó un asistente de IA para redactar el borrador y preparar las pruebas. La revisión del autor está pendiente.
