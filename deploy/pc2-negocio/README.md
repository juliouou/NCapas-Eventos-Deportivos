# PC 2 — Nivel de Aplicación / Lógica de Negocio (`api-negocio`)

Este nodo ejecuta el backend Django + Django REST Framework con Gunicorn en el puerto `8001`.
Es la única capa autorizada para conectarse a PostgreSQL en PC 3 (`5432`) y expone únicamente `/api/v1/` hacia PC 1.

## Despliegue rápido en PC 2

1. Copiar `.env.example` a `.env` y reemplazar `<IP_PC1>`, `<IP_PC2>` y `<IP_PC3>` con las IPs privadas de la LAN.
2. Permitir en el firewall de PC 2 el puerto TCP `8001` únicamente desde `<IP_PC1>`.
3. Levantar el contenedor y aplicar migraciones sobre PC 3:

```bash
docker compose -f deploy/pc2-negocio/docker-compose.yml up -d --build
docker compose -f deploy/pc2-negocio/docker-compose.yml exec api-negocio python manage.py migrate
```

4. Verificar salud y conectividad con PC 3:

```bash
curl http://<IP_PC2>:8001/api/v1/health/
```
