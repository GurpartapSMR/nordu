# NORDU MCP server (stdio). No dependencies beyond Python.
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY tools/ tools/
RUN pip install --no-cache-dir . && rm -rf tools/__pycache__ tools/*.egg-info
ENV PYTHONUNBUFFERED=1
CMD ["nordu-mcp"]
