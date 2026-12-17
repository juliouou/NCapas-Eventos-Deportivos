#!/bin/sh
# Genera pg_hba.conf a partir de ALLOWED_APP_IP y arranca PostgreSQL.
# Se regenera en cada arranque: si cambia la IP de PC 2, basta editar .env
# y volver a ejecutar "docker compose up -d", sin borrar el volumen.
set -eu

HBA=/etc/postgresql/pg_hba.conf

: "${POSTGRES_DB:?falta POSTGRES_DB}"
: "${POSTGRES_USER:?falta POSTGRES_USER}"
: "${ALLOWED_APP_IP:?falta ALLOWED_APP_IP (IP de PC 2)}"

mkdir -p "$(dirname "$HBA")"
{
    echo "# Generado por entrypoint.sh. No editar a mano."
    echo "# TIPO  BASE  USUARIO  ORIGEN  METODO"
    echo "local all all trust"
    echo "host all all 127.0.0.1/32 scram-sha-256"
    echo "host all all ::1/128 scram-sha-256"
    # Acepta una o varias IPs (o rangos CIDR) separadas por comas.
    for ip in $(echo "$ALLOWED_APP_IP" | tr ',' ' '); do
        case "$ip" in
            */0) echo "ALLOWED_APP_IP no puede abrir la base a toda la red: $ip" >&2; exit 1 ;;
            */*) ;;
            *) ip="$ip/32" ;;
        esac
        echo "host \"$POSTGRES_DB\" \"$POSTGRES_USER\" $ip scram-sha-256"
    done
    echo "host all all 0.0.0.0/0 reject"
    echo "host all all ::/0 reject"
} > "$HBA"
chmod 644 "$HBA"

exec docker-entrypoint.sh postgres \
    -c hba_file="$HBA" \
    -c log_connections=on
