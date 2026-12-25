FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN useradd --create-home --uid 10001 evalops
COPY pyproject.toml ./
COPY evalops ./evalops
RUN pip install --no-cache-dir .
COPY alembic.ini ./
COPY alembic ./alembic
USER evalops
EXPOSE 8080
CMD ["uvicorn", "evalops.api:app", "--host", "0.0.0.0", "--port", "8080"]
