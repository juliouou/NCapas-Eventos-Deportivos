# Nivel de Aplicación / Negocio (PC 2) - Django + DRF + Gunicorn
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencias del sistema para psycopg2 y utilidades de diagnóstico
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Instalar dependencias Python
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copiar código fuente
COPY . .

# Recolectar archivos estáticos para Django Admin / WSGI
RUN mkdir -p /app/staticfiles && \
    python manage.py collectstatic --noinput

EXPOSE 8001

CMD ["gunicorn", "eventos_deportivos.wsgi:application", "--bind", "0.0.0.0:8001", "--workers", "3", "--access-logfile", "-", "--error-logfile", "-"]
