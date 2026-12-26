FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m appuser && mkdir -p /app/uploads && chown -R appuser /app
USER appuser
EXPOSE 8000
# Hosting platforms inject PORT. Set WEB_CONCURRENCY=1 on small (512 MB) instances.
# 4 workers handle ~hundreds of concurrent users; AI work runs in the separate worker service.
CMD ["sh", "-c", "alembic upgrade head && gunicorn app.main:app -k uvicorn.workers.UvicornWorker -w ${WEB_CONCURRENCY:-4} -b 0.0.0.0:${PORT:-8000} --timeout 180"]
