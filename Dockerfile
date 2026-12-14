# Imagen de la práctica: Streamlit + SQLite, con las dependencias fijadas por uv.lock.
#
#   podman build -t malq-dashboard .
#   podman run --rm -p 8501:8501 malq-dashboard
#
# Los nombres de imagen van completos (con registro) porque podman, a diferencia
# de docker, no resuelve nombres cortos sin preguntar.
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim

WORKDIR /app

# Compila a bytecode al instalar (arranque más rápido), copia en vez de enlazar
# (la caché de uv no vive en la imagen final) y deja fuera las dependencias de desarrollo.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1

# 1) Solo las dependencias: esta capa se reutiliza mientras no cambie uv.lock.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project

# 2) El proyecto: código, paquete y base de datos de prueba.
COPY README.md app.py ./
COPY src ./src
COPY data ./data
RUN uv sync --locked

# El contenedor no necesita root para servir la página.
RUN useradd --create-home --uid 1000 app
USER app

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8501

# 0.0.0.0 para que el puerto publicado con -p sea accesible desde el navegador del host.
CMD ["streamlit", "run", "app.py", \
     "--server.address=0.0.0.0", \
     "--server.port=8501", \
     "--server.headless=true", \
     "--browser.gatherUsageStats=false"]
