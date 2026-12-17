---
status: proposed
date: 2026-12-17
decision-makers: Integrante 3 (nivel de datos)
consulted: pendiente de revisión por el Integrante 2
informed: Integrante 1
---

# Agregar caché Redis y trazas distribuidas solo si la latencia lo exige

## Contexto y planteamiento del problema

Con tres niveles físicos, una página recorre PC 1, PC 2 y PC 3. Las pantallas de resumen y los listados repiten las mismas lecturas. Además, si una petición es lenta, el `X-Request-ID` permite encontrarla en los registros, pero no muestra cuánto tardó cada nivel.

¿Conviene agregar desde ahora una caché y trazas distribuidas, o esperar a tener mediciones que lo justifiquen?

Es una puerta de dos vías: ambas piezas se pueden quitar sin perder datos, porque PostgreSQL sigue siendo la fuente de verdad. Es significativa porque agrega un componente de infraestructura y afecta al rendimiento de todo el sistema.

## Factores de decisión

En orden de prioridad, según ISO/IEC 25010:2023:

1. **Eficiencia de desempeño:** con 20 usuarios simultáneos, el p95 de `GET /api/v1/resumen/` debe mantenerse por debajo de 500 ms.
2. **Mantenibilidad (analizabilidad):** ante una petición lenta, se debe poder identificar qué nivel la causó.
3. **Adecuación funcional (corrección):** un usuario no debe ver datos desactualizados después de guardar un cambio.

El umbral de 500 ms y los 20 usuarios son una propuesta inicial del equipo, no una medición.

## Opciones consideradas

* Esperar, medir y agregar Redis con `cache-aside` y OpenTelemetry si se supera el umbral
* Agregar Redis y OpenTelemetry desde ahora
* Optimizar solo consultas e índices en PostgreSQL

## Resultado de la decisión

Opción propuesta: **esperar, medir y agregar Redis y OpenTelemetry solo si se supera el umbral**, porque hoy no hay mediciones que muestren un problema y una caché introduce el riesgo de datos desactualizados. Antes de agregarla, se deben revisar las consultas y los índices.

Nada de esta propuesta está implementado.

### Consecuencias

* Bueno, porque evita operar componentes que tal vez no hagan falta.
* Bueno, porque la condición para actuar queda escrita y se puede medir.
* Malo, porque, si aparece un problema de rendimiento, la solución no estará lista.
* Malo, porque sin trazas el diagnóstico seguirá siendo manual, comparando registros.
* Neutro, porque si se adopta Redis habrá que invalidar la caché en cada escritura de los servicios de PC 2.

### Confirmación

Experimento antes de aceptar o rechazar este ADR:

1. Cargar 1000 eventos y 5000 inscripciones de prueba.
2. Medir el p95 de `GET /api/v1/resumen/` y `GET /api/v1/eventos/` con 20 usuarios simultáneos durante 5 minutos.
3. Si el p95 supera 500 ms, revisar consultas e índices y volver a medir.
4. Si todavía lo supera, probar Redis y comparar. Se acepta si baja del umbral sin mostrar datos desactualizados tras una escritura.

## Pros y contras de las opciones

### Esperar, medir y agregar si hace falta

* Bueno, porque la decisión se basa en datos.
* Malo, porque exige hacer y mantener la medición.

### Agregar Redis y OpenTelemetry desde ahora

* Bueno, porque reduce lecturas repetidas y muestra el tiempo de cada nivel.
* Malo, porque agrega servicios, configuración e invalidación de caché sin un problema demostrado.

### Optimizar solo PostgreSQL

* Bueno, porque no agrega componentes ni riesgo de datos desactualizados.
* Malo, porque no elimina el viaje por la red entre PC 2 y PC 3.
* Malo, porque no mejora el diagnóstico entre niveles.

## Más información

**Y-statement:** En el contexto de tres niveles conectados por red, ante la posible latencia de lecturas repetidas, proponemos medir primero y agregar Redis y OpenTelemetry solo si el p95 supera 500 ms, y descartamos agregarlos desde ahora o limitarnos a optimizar PostgreSQL, para evitar complejidad sin justificación, aceptando que la solución no estará lista de inmediato.

* **Confianza:** media. Falta medir.
* **Vistas 4+1 afectadas:** física y de procesos.
* **ADRs relacionados:** ADR-0002 y ADR-0005.
* **Revisar si:** el p95 supera el umbral o se agrega un cuarto nodo.
* **Uso de IA:** se usó un asistente de IA para redactar el borrador. La revisión del autor está pendiente.
