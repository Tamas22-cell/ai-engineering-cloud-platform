FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends gcc && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN python -c "import scipy, qiskit; from langchain_mcp_adapters.client import MultiServerMCPClient; print('SCIPY', scipy.__version__, 'QISKIT', qiskit.__version__, 'MCP_ADAPTER_OK')"

RUN groupadd --gid 10001 appuser && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin appuser
ENV HOME=/home/appuser PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY . .
USER 10001:10001

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
