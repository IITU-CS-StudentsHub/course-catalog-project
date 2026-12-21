# Deploy Course Catalog behind Nginx Proxy Manager

Use the Docker Engine and Compose plugin on the VPS that already runs Nginx Proxy Manager. Use Compose 2.24.4 or newer for the production overlay. Point the website and API hostnames at the VPS. Nginx Proxy Manager manages public ports and HTTPS certificates. [Docker Compose merge rules](https://docs.docker.com/reference/compose-file/merge/)

Use the Docker network already attached to Nginx Proxy Manager. The name defaults to `proxy`. Set `PROXY_NETWORK` to the actual Docker network name if it differs. Compose attaches web and API to that external network without publishing host ports. PostgreSQL stays on a private network shared with the API. [Nginx Proxy Manager shared-network setup](https://nginxproxymanager.com/advanced-config/#best-practice-use-a-docker-network)

## Prepare the release

On the VPS, check out the revision that contains `docker-compose.prod.yml`. Run the commands below from the repository root using Python 3. The setup creates `.env.production` with private file permissions, generates three distinct credentials, and preserves an existing environment file.

```bash
umask 077
python3 - <<'PY'
from pathlib import Path
from secrets import token_urlsafe

config = Path(".env.production.example").read_text()
for name, length in (("POSTGRES_PASSWORD", 24), ("SECRET_KEY", 48), ("ADMIN_PASSWORD", 24)):
    config = config.replace(f"\n{name}=\n", f"\n{name}={token_urlsafe(length)}\n")
with Path(".env.production").open("x") as env:
    env.write(config)
PY
```

Set `DEPLOY_DOMAIN` to the website hostname, such as `catalog.example.com`, and `API_DOMAIN` to the API hostname, such as `api.catalog.example.com`. Enter hostnames without a scheme or path. Set `ADMIN_EMAIL`. The generated database password uses URL-safe characters because Compose assembles the connection URL. Keep `.env.production` on the server. `SECRET_KEY` must remain stable across redeploys so signed access tokens stay valid.

The first start applies migrations and creates the configured administrator on an empty database. The production database starts with an empty catalog. Use the admin panel to add courses and videos, or populate the defense catalog with the idempotent `seed_prod.py` script below (it seeds courses, tags, video lessons, posters, transcripts, embeddings, reviews and analytics history **without** creating any demo user accounts or passwords, keeping `SEC-11` intact). The bootstrap password applies when the account is first created. Changing the setting later leaves the existing account password in place.

```bash
compose_prod() {
  docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml "$@"
}

compose_prod config --quiet
compose_prod up -d --build --wait
compose_prod ps
compose_prod exec -T api alembic check
# Optional: populate the public catalog for the defense (idempotent, no demo accounts)
compose_prod exec -T api python seed_prod.py
# To replace previously seeded clips with updated slide presentations and transcripts:
compose_prod exec -T api python seed_prod.py --regenerate-videos
```

The public API and WebSocket URLs are built into the Next.js bundle. After changing the hostname, rebuild with `compose_prod up -d --build --wait`.

## Set up the two Proxy Hosts

Choose `http` as the upstream scheme and select the SSL certificate for each public hostname. Enable Force SSL on both. Enable Websockets Support for the API host.

| Domain from `.env.production` | Forward Hostname | Forward Port |
| --- | --- | --- |
| `DEPLOY_DOMAIN` | `course-catalog-prod-web` | `3000` |
| `API_DOMAIN` | `course-catalog-prod-api` | `8000` |

These names are Docker network aliases. The browser connects to `wss://<API_DOMAIN>/ws`, and Next.js uses `http://course-catalog-prod-api:8000` internally.

Set the website Proxy Host's request-body limit above `MAX_VIDEO_MB` so the application can enforce its own limit. For the default of 50 MiB, `client_max_body_size 64m;` in Advanced provides headroom. Applied upstream timeouts should allow the entire upload. Set `access_log off;` in Advanced for the API Proxy Host to keep search queries and WebSocket tickets out of its access log.

## Verify the public address

Use the configured HTTPS hostnames in place of `catalog.example.com` and `api.catalog.example.com`.

```bash
curl -I http://catalog.example.com
curl -fsS https://catalog.example.com/api/health
curl -fsS https://api.catalog.example.com/health
curl -sS -o /dev/null -w '%{http_code}\n' https://api.catalog.example.com/docs
curl -sS -o /dev/null -w '%{http_code}\n' https://api.catalog.example.com/openapi.json
```

Expect an HTTPS redirect, two healthy responses, and two `404` responses. Then sign in as the configured administrator, publish a lesson, and upload a video. With a student account, enroll, play and seek in the video, and verify that a like updates a second signed-in window.

For live AI, set `AI_MODE=live` and `OPENAI_API_KEY` in `.env.production`, then run `compose_prod up -d --wait api` and `compose_prod exec -T api python reindex.py`. Re-save existing lesson transcripts in the editor to index them with the selected embedding model. Mock mode is available for the initial smoke check.

`check_all.py` targets a separate development stack with demo fixtures and OpenAPI enabled. Run the steps above against the public production address.

## Run locally

Use the [README quick start](../README.md#quick-start) with the base `docker-compose.yml`. Open the website on `http://localhost:3000` and the API on `http://localhost:8000`.

## Updates and data

The project name `course-catalog-prod` keeps production volumes separate from the local development stack. Keep it stable across updates. PostgreSQL and videos have named volumes. A regular `compose_prod down` followed by `compose_prod up -d --wait` retains those volumes and the external network.

Before an update, take a database dump and a video archive together during a maintenance window. Pause changes to the catalog and media while both backups run. Store the files privately off the VPS.

```bash
umask 077
backup_dir=$(mktemp -d "$HOME/course-catalog-backup.XXXXXX")
compose_prod exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$backup_dir/catalog.dump"
compose_prod exec -T api tar -C /data/videos -czf - . > "$backup_dir/videos.tar.gz"
```

Once the new revision is on the VPS, use `compose_prod up -d --build --wait` and repeat the public checks. For startup issues, use `compose_prod logs --tail=100 api web` and inspect your existing Nginx Proxy Manager separately. Production keeps application audit events and omits Uvicorn's request lines and WebSocket handshake details.
