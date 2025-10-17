# Webb-site Python Scrapers (local CSV batch)

This folder contains a modern, local-first Python implementation of the Webb-site scrapers. Each scraper is an executable component that outputs one or more CSV files to a chosen directory. By default, they run in mock mode (no network) so you can validate the pipeline structure offline; flip a flag later to enable real scraping once credentials and endpoints are configured.

## Features
- Pluggable scraper registry with a common base class and typed outputs
- Local CSV batch generator for key use cases (with realistic mock schemas)
- Resilient HTTP client (when enabled): retries, timeouts, backoff
- Simple CLI to run all or selected scrapers, choose an output folder, and toggle mock mode

## Layout
- `scrapers/base.py` – base class and CSV writing helpers
- `scrapers/utils.py` – HTTP helpers, retry wrappers, time tools
- `scrapers/registry.py` – declares and registers all scrapers
- `scrapers/cli.py` – entrypoint to run scrapers
- `scrapers/*.py` – individual scraper implementations (start as mocks)

## Install

Create a virtual environment and install dependencies:

```zsh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

Generate CSVs for all scrapers into `./out` in mock mode:

```zsh
python -m scrapers.cli run --all --out ./out --mock
```

Run a specific scraper (e.g., buybacks) with today’s date range:

```zsh
python -m scrapers.cli run --only hkex_buybacks --out ./out --mock
```

Enable real HTTP calls later (requires site-specific setup):

```zsh
python -m scrapers.cli run --only hkma_efbs --out ./out --from 2024-01-01 --to 2024-12-31
```

### Live HKEX Buybacks

Set base URLs for MB and/or GEM buybacks (XLS files) via environment variables:

```zsh
export WEBB_MB_BUYBACKS_BASEURL="https://example.com/mb"
export WEBB_GEM_BUYBACKS_BASEURL="https://example.com/gem"
python -m scrapers.cli run --only hkex_buybacks --out ./out --from 2025-10-01 --to 2025-10-17
```

Notes:
- Expected filenames follow legacy patterns: `SRRPTYYYYMMDD.xls` (MB) and `SRGemRptYYYYMMDD.xls` (GEM).
- 404s are ignored (no report for a given day). Parsing is best-effort; malformed rows are skipped.

## Notes
- The current code ships with safe defaults and mock data to ensure immediate utility. Replace mock implementations incrementally with real data fetch/parse logic per source.
- Output CSV schemas are designed to be stable and closely mirror the legacy system’s needs, so the Classic ASP front-end (or any downstream process) can ingest them with minimal change.