FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY cypher ./cypher
RUN pip install --no-cache-dir . && useradd -m app
COPY results ./results
USER app
EXPOSE 8000
CMD ["uvicorn", "graphrag_platform.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
