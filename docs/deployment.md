# Deployment guide (AWS EC2)

**Author:** Maneth Mihisara Liyanage  
**Programme:** STEM-Link AI Engineer 3.0, AI Engineer Program (Extension Sprint)  
**Repository:** https://github.com/MLiyanage2005/agrivibes  
**Deployed system:** http://32.236.195.103:7860

AgriVibe runs on one EC2 server with Docker Compose: frontend, backend, FieldSat and market-mcp, on live Copernicus and Open-Meteo data.

```
Internet ──► :7860 frontend (only public port) ──► backend :8000 ──► fieldsat :8001 (MCP)
                                                              └──► market :8002 (MCP)
SSH :22 from the owner's IP only.   Backend, FieldSat and market: Compose network only.
```

## 1. Cost control
- AWS: a project spend limit in AWS Settings → Billing (or an AWS Budgets monthly cost alert).
- OpenAI: a monthly spending limit on the key.

## 2. Server
EC2 → Launch instance:
| Setting | Value |
|---|---|
| Image | Ubuntu Server 24.04 LTS, 64-bit x86 |
| Type | t3.medium (2 vCPU, 4 GB); `m7i-flex.large` if t3.medium is not allowed |
| Key pair | `agrivibe` (.pem) |
| Public IP | Auto-assign: Enable |
| Security group `agrivibe-sg` | SSH 22 from **My IP**; Custom TCP **7860** from 0.0.0.0/0; nothing else |
| Storage | 20 GiB gp3 |

## 3. Connect (Windows PowerShell)
```
icacls agrivibe.pem /inheritance:r
icacls agrivibe.pem /grant:r "$($env:USERNAME):(R)"
ssh -i agrivibe.pem ubuntu@<PUBLIC-IP>
```

## 4. Install Docker
```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu
newgrp docker
```

## 5. Code and secrets
```bash
git clone https://github.com/MLiyanage2005/agrivibes.git
cd agrivibes
nano .env        # values below
chmod 600 .env
```
`.env` (never committed, never in an image):
```
OPENAI_API_KEY=...
PINECONE_API_KEY=...
COPERNICUS_CLIENT_ID=...
COPERNICUS_CLIENT_SECRET=...
MODERATION=true
FRONTEND_PORT=7860
LANGFUSE_PUBLIC_KEY=...
LANGFUSE_SECRET_KEY=...
LANGFUSE_BASE_URL=https://cloud.langfuse.com
LANGFUSE_ENVIRONMENT=production
```
`MARKET_URL` and `FIELDSAT_URL` are set by `compose.yaml`.

## 6. Start and check
```bash
docker compose up -d --build
docker compose ps          # 4 services healthy; 0.0.0.0:7860 only on frontend
docker compose logs backend | grep -E "FieldSat tools|Market tools"
```
- `http://<PUBLIC-IP>:7860` opens the chat.
- `http://<PUBLIC-IP>:8000/health` times out (backend not public).
- Langfuse shows the traces under environment `production`.

The Pinecone index is shared with development, so the sample PDFs are already indexed; uploading them again would store duplicates.

## Production settings
| Requirement | How |
|---|---|
| No auto-reload | Every Dockerfile runs uvicorn without `--reload` |
| `LANGFUSE_ENVIRONMENT=production` | In the server `.env` |
| Timeout ≥ 180 s | No reverse proxy in front; the frontend calls the backend with `AGRIVIBE_TIMEOUT=180` |
| Secrets | Only in `/home/ubuntu/agrivibes/.env`, mode 600 |

## Update
Change code on a laptop, merge to `main`, then on the server: `git pull && docker compose up -d --build`. The server never pushes.

## When a service goes down
| Service down | Effect |
|---|---|
| market | App keeps working; price answers say prices are unavailable; recovers without a backend restart |
| FieldSat at runtime | The weather and farm context findings are empty and the answer says so |
| FieldSat at backend startup | Backend refuses to start (fail fast); `restart: unless-stopped` retries |
| backend | Frontend shows an error; Docker restarts it |

## Tear-down plan (after the viva)
1. EC2 → Terminate the instance (deletes its disk).
2. Delete security group `agrivibe-sg` and key pair `agrivibe`.
3. Rotate the OpenAI, Pinecone, Langfuse and Copernicus keys.
4. Keep the budget alert until the final bill shows no EC2 charges.

Do not stop the instance before the viva: a restart gives it a new public IP.
