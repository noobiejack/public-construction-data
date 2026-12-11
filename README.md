# Public Construction Data Collector

Collects **public** construction and industry data (permits, public records, open datasets) into normalized JSON Lines, with source, license, and retrieval date on every record.

Scope: public sources only. It does not collect private email, internal communications, customer records, or data from systems you don't own.

## Layout

- `scraper/http_client.py` – robots.txt checks, rate limiting, retries, honest User-Agent
- `scraper/connectors/` – one connector per source type (`socrata` included)
- `scraper/run.py` – runs enabled sources, writes `output/*.jsonl`
- `sources.json` – source list; set `"enabled": true` to run a source
- `.github/workflows/scrape.yml` – weekly run, then uploads to Google Drive via rclone

## Local run

```bash
pip install -r requirements.txt
set SCRAPER_CONTACT=you@example.com        # Windows; use export on bash
python -m scraper.run --config sources.json --out output
python -m pytest tests
```

## Connectors

| Type | Sources | Notes |
|---|---|---|
| `socrata` | Chicago permits (enabled), NYC DOB filings (disabled) | Socrata open-data portals |
| `ocds` | UK Find a Tender (enabled) | OCDS release packages. Cursor paging is only followed if the response exposes a next link; the docs don't show it, so check output for the "no next-page cursor" message. |
| `sam_gov` | US federal opportunities (enabled) | Needs `SAM_API_KEY` secret. Date window max 1 year. |
| `files` | Open BIM sample files (disabled, empty) | Fetches only listed URLs, each with a declared license. Add URLs after checking each repo's license. |

AusTender (Australia) is not yet a connector. Its API base URL and authentication were conflicting in the sources I checked, so verify the current Swagger documentation first, then add it as an `ocds` source.

## Adding a source

1. If the site offers an API or open-data portal, use an existing connector with new config.
2. Otherwise write a connector in `scraper/connectors/`, subclass `Connector`, and register it in `connectors/__init__.py`.
3. Check the site's terms and robots.txt before enabling it. Record the license in `sources.json`.

## GitHub setup (keep this repo PRIVATE)

Secrets (Settings → Secrets and variables → Actions):

- `SCRAPER_CONTACT` – contact string for the User-Agent (no personal data required)
- `SAM_API_KEY` – free key from SAM.gov (Account Details page) for the US federal opportunities connector
- `RCLONE_CONFIG_B64` – base64 of an `rclone.conf` with a Google Drive remote named `gdrive`:

  ```bash
  rclone config            # create remote "gdrive", type "drive", authorize your account
  base64 -w0 ~/.config/rclone/rclone.conf   # paste output as the secret value
  ```

Keep the repo private: scraped output and logs must not be public. Public-repo Actions also doesn't give you extra compute worth the exposure.

## Notes

- Verify each source's license before reusing data commercially.
- Rate limits are set in `sources.json` (`min_delay_seconds`). Don't lower them.
