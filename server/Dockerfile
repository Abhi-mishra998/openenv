# ── Base image ──────────────────────────────────────────────────────────────
FROM python:3.12-slim

WORKDIR /app

# ── System dependencies ──────────────────────────────────────────────────────
RUN apt-get update && \
    apt-get install -y --no-install-recommends git curl && \
    rm -rf /var/lib/apt/lists/*

# ── Install uv for fast, reproducible dependency management ──────────────────
RUN curl -LsSf https://astral.sh/uv/install.sh | sh && \
    mv /root/.local/bin/uv /usr/local/bin/uv

# ── Copy dependency manifests first (layer caching) ─────────────────────────
COPY pyproject.toml uv.lock ./

# ── Install all dependencies from the locked lockfile ───────────────────────
RUN uv sync --frozen --no-editable

# ── Copy application code ────────────────────────────────────────────────────
COPY . .

# ── Environment ─────────────────────────────────────────────────────────────
ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app:$PYTHONPATH"

# ── Non-root user for security ───────────────────────────────────────────────
RUN useradd -ms /bin/bash appuser
USER appuser

# ── Expose port ──────────────────────────────────────────────────────────────
EXPOSE 8000

# ── Health check ─────────────────────────────────────────────────────────────
# Falls back to /reset if /health is not registered (openenv default)
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -sf -o /dev/null -w "%{http_code}" http://localhost:8000/state | grep -qE "^2" || exit 1

# ── Entrypoint ───────────────────────────────────────────────────────────────
# Run uvicorn pointing at the app module path as it appears in PYTHONPATH
CMD ["uvicorn", "server.app:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]
