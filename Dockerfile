FROM python:3.11-slim

WORKDIR /app

# Dependências do sistema
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copiar dependências
COPY requirements-docker.txt requirements-docker.txt
RUN pip install --no-cache-dir -r requirements-docker.txt

# Copiar código do robô
COPY . .

# Baixar dados NLTK necessários
RUN python -c "import nltk; nltk.download('vader_lexicon', quiet=True)" 2>/dev/null || true

# Diretório de dados
RUN mkdir -p /app/data

EXPOSE 8501

# Dashboard Streamlit por padrão
CMD ["streamlit", "run", "dashboard.py", "--server.address=0.0.0.0", "--server.port=8501"]
