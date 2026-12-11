FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY cypher ./cypher
RUN pip install --no-cache-dir . && useradd -m -u 10001 app
COPY results ./results
ENV AUDIT_LOG_PATH=/tmp/audit.log.jsonl
USER 10001
EXPOSE 8000
CMD ["uvicorn", "graphrag_platform.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
