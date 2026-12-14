# Stage 1: build the web frontend
FROM node:20-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# Stage 2: Python server that also serves the built frontend
FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src/ ./src/
RUN pip install --no-cache-dir .
COPY --from=web /web/dist /app/web/dist
ENV RIPARIA_DB=/data/riparia.db \
    RIPARIA_STATIC=/app/web/dist \
    PYTHONUNBUFFERED=1
RUN mkdir -p /data
EXPOSE 8080
CMD ["uvicorn", "riparia.server.app:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers"]
