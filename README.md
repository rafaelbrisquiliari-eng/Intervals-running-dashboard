# Running Performance Center — Intervals.icu

Dashboard web pessoal com backend FastAPI. A API Key fica no servidor, nunca no JavaScript do navegador. O dashboard exige usuário e senha via HTTP Basic.

## Requisitos
- Python 3.11+
- API Key pessoal do Intervals.icu

## Configuração
1. Crie uma cópia de `.env.example` chamada `.env`.
2. Em Intervals.icu, abra Settings → Developer Settings e gere uma API Key.
3. Cole a chave em `INTERVALS_API_KEY` no `.env`. Não compartilhe essa chave no chat nem faça commit dela.
4. Defina `DASHBOARD_USERNAME` e `DASHBOARD_PASSWORD` com credenciais fortes.
5. Instale e execute:

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload
```

5. Abra http://127.0.0.1:8000

## Deploy no Render
- Runtime: Python 3
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app:app --host 0.0.0.0 --port $PORT`
- Environment Variables: `INTERVALS_API_KEY`, `INTERVALS_ATHLETE_ID=0`, `REFRESH_MINUTES=15`, `DASHBOARD_USERNAME` e `DASHBOARD_PASSWORD`.
- Gere uma senha forte e exclusiva para o dashboard. Não coloque nenhum segredo no repositório.

## Sincronização
O backend consulta atividades e wellness na inicialização e a cada `REFRESH_MINUTES` (padrão: 15). O botão Atualizar força uma consulta. O cache mantém os dados em memória.

## Próximas etapas
- Confirmar os nomes/campos de CTL, ATL e Form retornados na conta.
- Acrescentar análise detalhada de streams/laps, zonas e recordes.
- O dashboard e as rotas de dados exigem autenticação HTTP Basic. Mantenha todas as credenciais apenas nas variáveis de ambiente do provedor.
- Para atualização quase instantânea, registrar webhooks do Intervals.icu e validar o segredo recebido.
