# Deployment

## Docker (single host)

```bash
cp .env.example .env   # fill in real values
docker compose up -d --build
```

This runs Postgres and the API in two containers on one host, suitable for
a small team's internal tool or an early-stage deployment. The API image
has a `HEALTHCHECK` hitting `/health` so `docker ps` and orchestrators can
tell if it's actually serving traffic, not just running.

## AWS reference architecture (when this outgrows a single host)

```mermaid
flowchart LR
    Client[n8n / Client] --> ALB[Application Load Balancer]
    ALB --> ECS[ECS Fargate<br/>API containers]
    ECS --> RDS[(RDS PostgreSQL)]
    ECS --> SM[Secrets Manager<br/>API keys]
    ECS --> CW[CloudWatch Logs/Metrics]
    ECS -->|outbound| Anthropic[Anthropic API]
    ECS -->|outbound| Tavily[Search Provider]
    ECS -->|outbound| SMTP[SMTP / SES]
    ECS -->|outbound| Notion[Notion API]
```

- **ECS Fargate** for the API — no servers to patch, scales on request
  count/CPU.
- **RDS PostgreSQL** instead of the compose-managed Postgres container.
- **Secrets Manager** for `ANTHROPIC_API_KEY`, `TAVILY_API_KEY`,
  `SMTP_PASSWORD`, `NOTION_API_KEY` — injected as container environment
  variables at deploy time, never baked into the image.
- **CloudWatch** for logs and basic metrics (request count, error rate,
  container CPU/memory).
- **ALB** terminates TLS and can host the rate limiting mentioned in
  `docs/security.md`.

This architecture is a recommendation for scaling beyond a single host, not
a claim that it is currently deployed — see **Project Maturity** in the
README.

## Environment configuration checklist

Before deploying anywhere beyond local dev:

- [ ] `API_KEY` set to a long random value (auth is disabled if blank)
- [ ] `DATABASE_URL` points at a real, backed-up PostgreSQL instance
- [ ] `ANTHROPIC_API_KEY` and `SEARCH_PROVIDER` + matching key set
- [ ] SMTP or Notion credentials set if those delivery channels are used
- [ ] `LOG_LEVEL=INFO` (or `WARNING` in high-volume environments)
- [ ] Reverse proxy / gateway rate limiting configured (see security.md)

## Restart strategy

`docker-compose.yml` sets `restart: unless-stopped` on both services. In
ECS, this maps to the service's desired-count + health-check-based
replacement — an unhealthy task (failing `/health`) is drained and
replaced automatically.
