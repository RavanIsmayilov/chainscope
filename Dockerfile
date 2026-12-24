FROM python:3.13-slim

WORKDIR /app
RUN useradd --system --no-create-home chainscope

COPY pyproject.toml README.md ./
COPY src ./src
# pip is not needed at run time, and the scanner reports the old libraries inside it.
RUN pip install --no-cache-dir . && pip uninstall --yes pip

COPY alembic.ini ./
COPY alembic ./alembic
COPY examples/networks ./examples/networks

USER chainscope
EXPOSE 8000
CMD ["chainscope-api"]
