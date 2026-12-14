
FROM python:3.12-slim

WORKDIR /app

# Python environment
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Install dependencies
COPY requirements.txt .

RUN pip install --no-cache-dir --default-timeout=300 --retries=10 -r requirements.txt

# Copy application source
COPY . .

# Collect static files
RUN python manage.py collectstatic --noinput

# Application port
EXPOSE 8000

# Run database migrations and start Gunicorn
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2 --timeout 120"]
