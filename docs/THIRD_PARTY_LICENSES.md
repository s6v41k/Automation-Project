# Third-party licences and dependency audit

Audited 2026-12-15. Re-run it with the commands at the bottom; CI now runs the
vulnerability checks on every push.

## Libraries shipped with the app

| Codebase | Licences found (production dependencies) | Copyleft? | Known vulnerabilities |
|---|---|---|---|
| Frontend (`frontend/`) | MIT 24, OFL-1.1 3 (the Inter, Space Grotesk and JetBrains Mono fonts), BSD-2-Clause 1, BSD-3-Clause 1, ISC 1 | None | 0 (`npm audit --omit=dev`) |
| MCP server (`mcp-server/`) | MIT 108, ISC 7, BSD-3-Clause 2, BSD-2-Clause 1 | None | 0 (`npm audit --omit=dev`) |
| Backend (`backend/`, Python) | MIT, BSD-2/3-Clause (incl. reportlab, for invoice PDFs), Apache-2.0, ISC, PSF-2.0, Unlicense, MIT-0 | None in what ships (see note) | None known (`pip-audit`) |

(npm's "UNLICENSED" entry in each Node report is our own private package.)

Note on the one MPL-2.0 package, `certifi`: it's only pulled in by `httpx`, which is a
test-only dependency (`requirements-dev.txt`), so it isn't in the production image. MPL-2.0 is
file-level copyleft and we use it unmodified anyway.

### What the audit found and fixed

- **Python dependencies were out of date with real CVEs** — `pyjwt` 2.9.0 (22 advisories),
  `starlette` 0.38.6 via `fastapi` 0.115.0 (14) and `cryptography` 43.0.1 (10). Upgraded to
  `pyjwt` 2.15.1, `cryptography` 51.0.1, `fastapi` 0.168.1 (`starlette` 1.10) and
  `prometheus-fastapi-instrumentator` 8.1.1 (the old one can't run on Starlette 1.x).
- **`passlib` replaced by `bcrypt` called directly.** passlib is unmaintained and breaks with newer
  bcrypt releases. Existing password hashes are unaffected — both write standard `$2b$` hashes, and a
  test pins that.
- **MCP server: `zod` 3.25.76 had a high-severity advisory** (GHSA-mrhx-c7xc-m3w5, memory exhaustion on
  oversized collections). Upgraded to 4.6.7. We were never exposed in practice (our tool schemas take
  only integers) but it isn't worth carrying.
- **`mcp-server/` had no lockfile**, so builds weren't reproducible and `npm audit` couldn't run. Added
  `package-lock.json`.

## Services that run alongside the app (not linked into our code)

| Service | Licence | What it means for us |
|---|---|---|
| **n8n** | Sustainable Use License ("fair-code" — **not** OSI open source) | Fine for running our *own/the client's* internal business automation, which is what this is. Not allowed: selling n8n itself, or offering it to others as a hosted service or white-label product. **Confirm with the client**, and check n8n's current licence text before launch; if the use ever changes, n8n sells a commercial licence. |
| **Grafana** (OSS) | AGPL-3.0 | Run unmodified as a separate internal service, so nothing needs publishing. The AGPL's source-sharing duty applies if we modify Grafana and let others use it over a network. Our dashboards and config files are ours. |
| Prometheus, Alertmanager | Apache-2.0 | No restrictions that matter here. |
| Mailpit | MIT | Dev-only mail catcher; not part of a production deployment. |
| MySQL 8 (Community) | GPL-2.0 (with FOSS exception) | A separate network service we neither modify nor distribute. Fine. |

## Fonts, images and other assets

- **Inter** (SIL Open Font License 1.1), self-hosted through `@fontsource-variable/inter`. Before this
  audit the site loaded it from Google Fonts on every page view — a third-party request carrying the
  visitor's IP address before any consent. That's gone; the served HTML now makes no third-party calls.
- **Space Grotesk** and **JetBrains Mono** (both SIL Open Font License 1.1), self-hosted through
  `@fontsource-variable/space-grotesk` and `@fontsource-variable/jetbrains-mono`. Used for headings and
  for the monospace labels of the blueprint theme. Same as Inter: bundled with the app, no third-party request.
- **Favicon**: drawn for this project. There are no stock photos, no raster images, no third-party
  artwork and no logos of customers or other companies anywhere in the app. Seed data uses the reserved
  `.example` domain.

## Re-running the audit

```
# Node (run inside the containers, or locally)
docker compose exec web npx --yes license-checker --production --summary
docker compose exec web npm audit --omit=dev
docker compose exec mcp npx --yes license-checker --production --summary
docker compose exec mcp npm audit --omit=dev

# Python
docker compose exec api pip install pip-licenses pip-audit
docker compose exec api pip-licenses --summary
docker compose exec api pip-audit -r requirements.txt
```
