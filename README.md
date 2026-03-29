# AI Competitor SKU Matcher

This project is a hosted web service (Flask) that allows users to:

- Enter the client website.
- Enter competitor websites in order of preference.
- Upload an Excel sheet of SKUs (buyline + product description).
- Enter special directions.
- Optionally provide login path + credentials for logged-in price extraction.
- Download an output Excel with match links, prices, match tags, and summary metrics.

## End-user workflow (website only)

1. Open the deployed website URL.
2. Fill in client website, competitors, and optional directions/login details.
3. Upload SKU Excel.
4. Click **Process and Download Excel**.
5. Downloaded workbook includes:
   - `SKU Results` sheet with link, `public_price`, `logged_in_price`, match metadata.
   - `Run Summary` sheet with totals and averages.

No command line usage is required for end users.

## What the app outputs

- Original SKU rows plus columns:
  - `match_type` (`Exact` when MPN aligns, otherwise `Functional`)
  - `matched_competitor`
  - `matched_link`
  - `public_price`
  - `logged_in_price`
  - `match_confidence`
  - `match_reason`
- `Run Summary` sheet with totals and metadata.

## Deploy (for your hosting/admin team)

### Option A: Render (recommended)

1. Push this repository to GitHub.
2. In Render, create a **Web Service** from the repo.
3. Render will detect `render.yaml` and deploy automatically.
4. Share the Render URL with users; they can use the website directly.

### Option B: Any container platform

- A `Dockerfile` is included.
- Deploy to AWS App Runner, Azure Container Apps, Fly.io, Railway, Cloud Run, etc.

## Notes

- Scraping and login behavior are best-effort and may require per-site selector/login customization.
- Respect target site terms, rate limits, and legal/compliance requirements.
