# Deployment

DatasetDoctor is a single stateless container with no database, no queue and
no outbound network calls. Any host that can run a container works.

## Docker

```bash
docker build -t dataset-doctor .
docker run --rm -p 8000:8000 \
  -e MAX_UPLOAD_MB=10 \
  -e MAX_ROWS=100000 \
  dataset-doctor
```

The image runs as a non-root user and includes a `HEALTHCHECK` against
`/health`.

## Render

1. New **Web Service** → connect the GitHub repo.
2. Runtime: **Docker**.
3. Health check path: `/health`.
4. Set `MAX_UPLOAD_MB`, `MAX_ROWS` and `MAX_COLUMNS` as needed.
5. Free instances sleep after inactivity; the first request will be slow.

## Railway / Fly.io

Any Dockerfile-based deploy works without changes. Expose port `8000` (the
Dockerfile honours `$PORT`) and point health checks at `/health`.

```bash
# Fly.io example
fly launch --no-deploy
fly deploy
```

## Hugging Face Spaces

1. Create a Space with the **Docker** SDK.
2. Push this repository to the Space remote.
3. The Space expects the app on port `7860`. Either set `PORT=7860` or map
   externally.

## Reverse proxy

Terminate TLS at nginx/Caddy and add:

- request body limit slightly above `MAX_UPLOAD_MB`,
- rate limiting (analysis is CPU-bound),
- authentication if uploads contain private data,
- `proxy_read_timeout` of at least 60s for large-but-allowed files.

Example nginx fragment:

```nginx
location / {
    client_max_body_size 6m;
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_read_timeout 60s;
}
```

## Sizing

Analysis is in-memory pandas work. Approximate peak memory is

```text
rows × columns × average cell size × 3–5
```

For the defaults (50k rows, 200 columns, mostly short strings) allow 512 MB.
Raise limits only with more RAM.

## CI usage

The CLI is designed for pipelines:

```yaml
- name: Data quality gate
  run: |
    dataset-doctor data/train.csv --target churn --fail-under 70 --format json -o quality.json
```

Exit codes:

| Code | Meaning |
| --- | --- |
| `0` | Report generated, score at or above `--fail-under` |
| `1` | Report generated, score below `--fail-under` |
| `2` | File could not be loaded |

## Environment

| Variable | Default | Notes |
| --- | --- | --- |
| `MAX_UPLOAD_MB` | `5` | 1–50 |
| `MAX_ROWS` | `50000` | 100–200000 |
| `MAX_COLUMNS` | `200` | 2–1000 |
| `SAMPLE_SIZE` | `5` | Values shown per column |
| `HIGH_CARDINALITY_MIN` | `20` | Minimum unique values |
| `HIGH_CARDINALITY_RATIO` | `0.50` | Unique / non-null |
| `CORRELATION_THRESHOLD` | `0.90` | Absolute Pearson |
| `ALLOWED_ORIGINS` | empty | CORS disabled when empty |
| `PORT` | `8000` | Docker CMD only |
