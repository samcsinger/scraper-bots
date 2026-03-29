# AI Competitor SKU Matcher

This project is a hosted web service (Flask) that allows users to:

- Enter the client website.
- Enter competitor websites in order of preference.
- Upload an Excel sheet of SKUs (buyline + product description).
- Enter special directions.
- Download an output Excel with match links, prices, match tags, and summary metrics.

## What the app outputs

- Original SKU rows plus columns:
  - `match_type` (`Exact` when MPN aligns, otherwise `Functional`)
  - `matched_competitor`
  - `matched_link`
  - `public_price`
  - `logged_in_price` (blank unless auth scraping is integrated)
  - `match_confidence`
  - `match_reason`
- `Run Summary` sheet with totals and metadata.

## Deploy (no local install needed for end users)

### Option A: Render (recommended)

1. Push this repository to GitHub.
2. In Render, create a **Web Service** from the repo.
3. Render will detect `render.yaml` and deploy automatically.
4. Share the Render URL with users; they can use the website directly.

### Option B: Any container platform

- A `Dockerfile` is included.
- Deploy to AWS App Runner, Azure Container Apps, Fly.io, Railway, Cloud Run, etc.

## Notes

- The scraper uses a generic `/search?q=` strategy and HTML price extraction.
- Site-specific selectors/login workflows should be added for production-grade accuracy.
