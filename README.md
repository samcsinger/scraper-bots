# AI Competitor SKU Matcher

This project is a hosted web service (Flask) that allows users to:

- Enter the client website.
- Enter competitor websites in order of preference.
- Upload an Excel sheet of SKUs (buyline + product description).
- Enter special directions.
- Optionally provide login path + credentials for logged-in price extraction.
- Download an output Excel with match links, prices, match tags, and summary metrics.

## Important: GitHub repo page vs live app

Opening the repository on github.com shows files/docs only. The web form runs on a deployed web URL.

## No-command-line setup (GitHub UI only)

Use these steps one time; after that, each merge to `main` auto-deploys.

1. In Render, create a **Web Service** from this repo.
2. In Render service settings, copy your **Deploy Hook** URL.
3. In GitHub repo settings → **Secrets and variables** → **Actions**:
   - Add secret name: `RENDER_DEPLOY_HOOK_URL`
   - Value: your Render deploy hook URL
4. Merge your PR to `main` in GitHub.
5. GitHub Actions will trigger Render deploy automatically (`.github/workflows/render-deploy.yml`).
6. Open your Render service URL to use the form.

No local terminal steps are required for this flow.

## End-user workflow (website only)

1. Open the deployed website URL.
2. Fill in client website, competitors, and optional directions/login details.
3. Upload SKU Excel.
4. Click **Process and Download Excel**.
5. Downloaded workbook includes:
   - `SKU Results` sheet with link, `public_price`, `logged_in_price`, match metadata.
   - `Run Summary` sheet with totals and averages.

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

## Deploy details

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
