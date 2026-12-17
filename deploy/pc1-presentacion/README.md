# Despliegue de PC 1 — Nivel Web / Presentación (Nginx + Django UI)

Este paquete despliega únicamente la **Capa de Presentación** en la **Computadora 1 (PC 1)** dentro de la red local (LAN). No contiene base de datos ni credenciales de PostgreSQL.

## Requisitos previos

- PC 3 (PostgreSQL) y PC 2 (API de Negocio) deben estar levantadas y accesibles en la misma LAN.
- Docker Desktop / Docker Engine con `docker compose` instalado.
- Puerto TCP `80` permitido en el firewall de PC 1 para acceso desde navegadores de la red local.

### Regla rápida de firewall

- **Windows (PowerShell como Administrador)**:
  ```powershell
  New-NetFirewallRule -DisplayName "NCapas PC1 HTTP 80" -Direction Inbound -LocalPort 80 -Protocol TCP -Action Allow
  ```
- **Linux (UFW)**:
  ```bash
  sudo ufw allow 80/tcp
  ```

## Pasos de despliegue

1. Copiar `.env.example` a `.env` dentro de `deploy/pc1-presentacion/`:
   ```bash
   cp .env.example .env
   ```
2. Editar `.env` reemplazando:
   - `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` con la IP privada real de **PC 1**.
   - `BACKEND_API_URL=http://<IP_PC2>:8001/api/v1` con la IP privada real de **PC 2**.
3. Construir y levantar los contenedores desde `deploy/pc1-presentacion/`:
   ```bash
   docker compose up -d --build
   ```
4. Verificar estado y acceso:
   - `docker compose ps` (ambos contenedores `web-ui` y `nginx` en estado `Up` / `healthy`).
   - Abrir `http://<IP_PC1>/` en el navegador.
   - Ver trazas con `X-Request-ID`: `docker compose logs -f`.
