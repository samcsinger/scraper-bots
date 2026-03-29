# Competitive SKU Match Runner (MVP)

This app provides a web form where a user can enter:

- Client website
- Competitor websites in preferred order
- SKU Excel upload
- Special directions

It returns a downloadable Excel workbook containing:

- The original SKU rows
- Output columns for match type, competitor, link, public price, logged-in price, confidence, and reasoning
- A separate `Run Summary` sheet with aggregate totals and metadata

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open `http://localhost:8000`.

## Notes

This is an MVP scaffold that demonstrates the full workflow and file I/O contract.
The current price/link resolution logic is intentionally deterministic and should be replaced
with real competitor-specific scraping agents (e.g., Playwright + authenticated sessions) before production use.
