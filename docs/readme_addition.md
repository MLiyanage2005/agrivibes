## Extensions (Case 1 and Case 7)

**Demo video (8 min):  https://drive.google.com/drive/folders/1iXJitKsVv8p85UV5ryk27QYAT1ZZ9pff?q=sharedwith:public%20parent:1iXJitKsVv8p85UV5ryk27QYAT1ZZ9pff


By **Maneth Mihisara Liyanage**, STEM-Link AI Engineer 3.0, AI Engineer Program (Extension Sprint). Deployed at http://32.236.195.103:7860.

- **Case 1, The Fifth Specialist:** `market-mcp/` serves made-up paddy prices over MCP; a Market Agent answers price and sell-or-wait questions. See `docs/extension.md`.
- **Case 7, Language Layer:** Sinhala questions are answered in Sinhala around the unchanged English agents, with a number check. `/chat` also returns `language` and `translation`.

### New environment variables
| Variable | Where | Default | Meaning |
|---|---|---|---|
| `MARKET_URL` | backend (set in `compose.yaml`) | `http://127.0.0.1:8002/mcp` | The market-mcp server. Optional: the app starts without it. |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | root `.env` | none | Langfuse tracing (add them to the root `.env`) |
| `LANGFUSE_ENVIRONMENT` | root `.env` | `production` in Compose | `development` on a laptop, `production` on the server |

The Sinhala glossary is `backend/src/agrivibe/service/glossary.json` (edit freely).

### Run
```
cp .env.example .env      # fill in the keys, add the Langfuse lines
docker compose up -d --build
```
Open http://localhost:7860.

### Test
```
cd backend && uv run pytest
cd ../market-mcp && uv run pytest
cd ../backend && uv run python -m evals.run_evals --set smoke --runs 3 --no-langfuse --no-pinecone
uv run python -m evals.gate
```

### Deploy
See `docs/deployment.md`.
