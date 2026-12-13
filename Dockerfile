# ---- Web application image ----
FROM python:3.12-slim

# Python behaves better in containers with these
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Run as a normal user, not root
RUN useradd --create-home --shell /usr/sbin/nologin appuser
WORKDIR /app

# Install dependencies first so Docker can cache this layer
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application code
COPY --chown=appuser:appuser . .
RUN chown appuser:appuser /app
USER appuser

EXPOSE 8000

# Simple health check against the home page
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/')" || exit 1

CMD ["gunicorn", "app:app", "--preload", "--workers", "2", "--bind", "0.0.0.0:8000"]
