# Inteligência Artificial e Contrabando Legislativo (`aderencia_legis`)

Aplicação Django para auditoria e análise legislativa com classificadores baseados em BERTimbau (`neuralmind/bert-base-portuguese-cased` e `freddutra/legal-bertimbau-detector-jabutis`) e síntese/parecer via LLM (`google.genai`).

## Pré-requisitos

- **Docker** e **Docker Compose** (`docker compose`)
- **Token do Hugging Face** (`HF_TOKEN`) com acesso ao modelo `freddutra/legal-bertimbau-detector-jabutis` (se aplicável)
- **Chave(s) da API do Gemini** configuradas conforme o serviço de parecer (`resultadoLLM.py`)

## Configuração de ambiente (`.env`)

Crie um arquivo `.env` na raiz do projeto (não versione este arquivo):

```env
SECRET_KEY=gere-uma-chave-segura-aqui
DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
CSRF_TRUSTED_ORIGINS=[http://127.0.0.1:4040](http://127.0.0.1:4040),http://localhost:4040,[http://127.0.0.1:8000](http://127.0.0.1:8000),http://localhost:8000
SQLITE_PATH=/app/db.sqlite3
HF_TOKEN=hf_seu_token_aqui

AXES_FAILURE_LIMIT=5
AXES_COOLOFF_TIME=1
AXES_LOCK_OUT_BY_COMBINATION_USER_IP=True