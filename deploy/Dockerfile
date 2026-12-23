# Lesson 5.3: the mock booking API and its MCP server in one small image. Built from the root of your fork, after
# `python generate_data.py`: only the five tables the look-ups read and the service notices go in, all invented.
FROM docker.io/library/python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi==0.168.3 starlette==1.11.1 uvicorn==0.58.0 pydantic==2.14.4 duckdb==1.5.6 pytz==2026.6 requests==2.34.2 mcp==2.4.0
COPY nexa_air_api/ nexa_air_api/
COPY nexa_air_mcp.py ./
COPY notebooks/rebooking_tools.py notebooks/
COPY Nexa-Air-Data-Scripts/nexa/__init__.py Nexa-Air-Data-Scripts/nexa/db.py Nexa-Air-Data-Scripts/nexa/
COPY Datasets/flights.csv Datasets/bookings.csv Datasets/travelers.csv Datasets/booking_segments.csv Datasets/seat_inventory.csv Datasets/
COPY Datasets/documents/api/service_notices.json Datasets/documents/api/
COPY deploy/serve.py deploy/
ENV PYTHONPATH=/app
CMD ["python", "deploy/serve.py"]
