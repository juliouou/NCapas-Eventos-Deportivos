# PC 3: nivel de datos

PostgreSQL 15 en Docker. Solo acepta conexiones de la IP de PC 2.

## Arranque

Desde la raíz del repositorio:

```bash
cp deploy/pc3-datos/.env.example deploy/pc3-datos/.env
# Editar .env: POSTGRES_PASSWORD y ALLOWED_APP_IP (IP de PC 2)
docker compose -f deploy/pc3-datos/docker-compose.yml up -d
docker compose -f deploy/pc3-datos/docker-compose.yml ps   # debe decir "healthy"
```

Las tablas no se crean aquí: las crea PC 2 con `python manage.py migrate`.

- **Si cambia la IP de PC 2:** editar `.env` y repetir `up -d`. Los datos se conservan.
- **Si cambia la contraseña:** PostgreSQL solo lee `POSTGRES_PASSWORD` la primera vez. Después hay que cambiarla con `ALTER USER`.
- **`down -v` borra el volumen con todos los datos.** Para apagar, usar `down` sin `-v`.

## Comprobar el acceso

```bash
python3 scripts/verificar_red.py lan --rol pc2 --host <IP_PC3>   # en PC 2: permitido
python3 scripts/verificar_red.py lan --rol pc1 --host <IP_PC3>   # en PC 1: bloqueado
```

Ejecutar siempre los dos: si PC 3 está apagada, PC 1 también aparece como bloqueada.

## Si PC 2 aparece rechazada

Con Docker Desktop (macOS y Windows), PostgreSQL puede ver una IP interna de Docker en lugar de la IP real. Para saber qué IP ve:

```bash
docker compose -f deploy/pc3-datos/docker-compose.yml logs db | grep "connection received"
```

- **Aparece la IP real de PC 2:** revisar `ALLOWED_APP_IP`.
- **Aparece la misma IP interna para PC 1 y PC 2:** `pg_hba.conf` no puede distinguirlas. Hay dos salidas:
  1. Usar una computadora con Linux como PC 3 (recomendado).
  2. Poner esa IP interna en `ALLOWED_APP_IP` y bloquear a PC 1 en el firewall del sistema. Sin ese bloqueo, PC 1 también podría entrar.

Firewall en macOS (las reglas se pierden al reiniciar):

```bash
echo "pass in quick proto tcp from <IP_PC2> to any port 5432
block in quick proto tcp from any to any port 5432" | sudo pfctl -a com.apple/ncapas -f -
sudo pfctl -E
# Para quitarlas:
sudo pfctl -a com.apple/ncapas -F rules
```

Firewall en Windows (PowerShell como administrador):

```powershell
New-NetFirewallRule -DisplayName "NCapas: bloquear PC1" -Direction Inbound -Protocol TCP -LocalPort 5432 -RemoteAddress <IP_PC1> -Action Block
# Para quitarla:
Remove-NetFirewallRule -DisplayName "NCapas: bloquear PC1"
```

Los comandos de firewall todavía no se han probado en las computadoras del equipo.
