# Security Policy

## Supported versions

| Version | Supported |
| --- | --- |
| `1.x` | ✅ |
| `< 1.0` | ❌ |

## Reporting a vulnerability

Please **do not open a public issue** for security problems.

1. Open a private GitHub security advisory:
   <https://github.com/R786P/dataset-doctor/security/advisories/new>
2. Include the affected version, a minimal CSV or request that reproduces the
   issue, and the impact you expect.
3. You should get an acknowledgement within 7 days. Please allow 90 days for a
   coordinated fix before public disclosure.

## Threat model

DatasetDoctor is a single-purpose, stateless analyser. It is designed to be
safe when exposed to untrusted CSV uploads, but it is **not** a multi-tenant
service and has no authentication.

### In scope

- Parser denial of service (zip bombs do not apply; CSV only, but huge rows do)
- Path traversal through sample names or filenames
- CSV formula injection reaching an exported report
- PII exposure through HTML/JSON output
- Server-side request forgery — not applicable, no outbound requests
- Dependency vulnerabilities in pinned packages

### Out of scope

- Anyone who can reach the service can upload a CSV. Deploy behind your own
  authentication or network controls if the data is sensitive.
- PII detection is heuristic and can miss values. Do not treat a clean report
  as a compliance guarantee.
- Denial of service by many legitimate-sized requests; use a reverse proxy with
  rate limits.

## Controls in place

| Risk | Control |
| --- | --- |
| Oversized uploads | `MAX_UPLOAD_MB` checked before parsing; streaming read capped at limit + 1 byte |
| Huge datasets | `MAX_ROWS`, `MAX_COLUMNS` enforced before analysis |
| Binary payloads | NUL-byte check, decode failure returns 400 |
| Path traversal | Samples come from a fixed allow-list and resolved inside `sample_data/`; upload filenames are display-only |
| Formula injection | Risky prefixes detected and reported; HTML autoescape is on |
| PII leakage | Values masked in reports and samples; raw values never rendered |
| XSS | Jinja2 autoescape, restrictive CSP, no inline scripts |
| Clickjacking | `X-Frame-Options: DENY`, `frame-ancestors 'none'` |
| MIME sniffing | `X-Content-Type-Options: nosniff` |
| Cache leakage | `Cache-Control: no-store` on analysis responses |
| Dependency drift | Pinned lockfile, `pip-audit` in CI |
| Static issues | `bandit` and CodeQL in CI |

## Deployment checklist

- Put the service behind HTTPS.
- Add authentication if the data is private.
- Set `MAX_UPLOAD_MB`, `MAX_ROWS` and `MAX_COLUMNS` for your host.
- Restrict `ALLOWED_ORIGINS` to known front-ends, or leave it empty.
- Run the container as a non-root user (the provided Dockerfile does).
- Keep the base image and pinned dependencies updated.
