FROM node:22-bookworm-slim AS weather
RUN npm install --prefix /opt/weather @pipeworx/mcp-open-meteo@0.2.1

FROM python:3.12-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 GRADIO_ANALYTICS_ENABLED=False
WORKDIR /app
COPY pyproject.toml README.md ./
COPY coffee_ai/ coffee_ai/
RUN pip install --no-cache-dir . && useradd --create-home coffee

FROM base AS tests
COPY tests/ tests/
RUN pip install --no-cache-dir pytest
USER coffee
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS mcp
USER coffee
CMD ["python", "-m", "coffee_ai.server"]

FROM base AS app
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 && rm -rf /var/lib/apt/lists/*
COPY --from=weather /usr/local/bin/node /usr/local/bin/node
COPY --from=weather /opt/weather /opt/weather
ENV WEATHER_COMMAND=/opt/weather/node_modules/.bin/mcp-open-meteo
USER coffee
WORKDIR /home/coffee
CMD ["python", "-m", "coffee_ai"]
