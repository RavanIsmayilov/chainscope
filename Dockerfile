FROM python:3.13-slim

WORKDIR /app
RUN useradd --system --no-create-home chainscope

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

COPY alembic.ini ./
COPY alembic ./alembic
COPY examples/networks ./examples/networks

USER chainscope
EXPOSE 8000
CMD ["chainscope-api"]
