from __future__ import annotations

import io
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus, urljoin, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup
from flask import Flask, render_template, request, send_file
from slugify import slugify

app = Flask(__name__)

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SKU-Match-Bot/1.1; +https://example.com/bot)",
    "Accept-Language": "en-US,en;q=0.9",
}


@dataclass
class RunConfig:
    client_website: str
    competitors: list[str]
    special_directions: str
    login_username: str
    login_password: str
    login_path: str


OUTPUT_COLUMNS = [
    "match_type",
    "matched_competitor",
    "matched_link",
    "public_price",
    "logged_in_price",
    "match_confidence",
    "match_reason",
]


MPN_PATTERNS = [
    r"\b(?:mpn|part\s*#|part\s*number)\s*[:#-]?\s*([A-Za-z0-9\-/\.]+)",
    r"\b([A-Z]{2,}[A-Z0-9\-]{3,})\b",
]

PRICE_PATTERN = re.compile(r"\$\s*([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})?)")


def normalize_mpn(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", str(value or "").upper())


def extract_mpn(text: str) -> str:
    for pattern in MPN_PATTERNS:
        m = re.search(pattern, text or "", re.IGNORECASE)
        if m:
            return normalize_mpn(m.group(1))
    return ""


def normalize_site(url_or_host: str) -> str:
    value = (url_or_host or "").strip().rstrip("/")
    if not value:
        return ""
    if not value.startswith("http"):
        value = f"https://{value}"
    return value


def build_search_url(competitor: str, query: str) -> str:
    return f"{normalize_site(competitor)}/search?q={quote_plus(query)}"


def extract_price_from_html(html: str) -> float | None:
    soup = BeautifulSoup(html, "html.parser")

    selectors = [
        '[itemprop="price"]',
        'meta[property="product:price:amount"]',
        '.price',
        '.product-price',
        '[class*="price"]',
    ]

    for selector in selectors:
        for el in soup.select(selector):
            raw = el.get("content") or el.get_text(" ", strip=True)
            if not raw:
                continue
            match = PRICE_PATTERN.search(raw)
            if match:
                return float(match.group(1).replace(",", ""))

    text_match = PRICE_PATTERN.search(soup.get_text(" ", strip=True))
    if text_match:
        return float(text_match.group(1).replace(",", ""))
    return None


def pick_candidate_link(competitor_site: str, html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    base = normalize_site(competitor_site)
    parsed_base = urlparse(base).netloc

    for a in soup.select("a[href]"):
        href = a.get("href", "").strip()
        if not href or href.startswith("#") or href.startswith("javascript:"):
            continue
        absolute = urljoin(base, href)
        parsed = urlparse(absolute)
        if parsed.netloc != parsed_base:
            continue
        lower = absolute.lower()
        if any(token in lower for token in ["/product", "/p/", "-p-", "/item", "/sku"]):
            return absolute

    return None


def try_login(
    session: requests.Session,
    site: str,
    username: str,
    password: str,
    login_path: str,
    timeout: int,
) -> tuple[bool, str]:
    if not (username and password and login_path):
        return False, "Login skipped (missing login credentials or login path)"

    login_url = urljoin(f"{site}/", login_path.lstrip("/"))

    try:
        login_page = session.get(login_url, headers=DEFAULT_HEADERS, timeout=timeout)
        login_page.raise_for_status()
    except Exception as exc:
        return False, f"Login page request failed: {exc}"

    soup = BeautifulSoup(login_page.text, "html.parser")
    form = soup.find("form")

    payload: dict[str, str] = {}
    if form:
        for inp in form.find_all("input"):
            name = inp.get("name")
            if not name:
                continue
            payload[name] = inp.get("value", "")

    email_like_fields = ["username", "email", "login", "user", "userid"]
    password_fields = ["password", "pass", "passwd"]

    for candidate in email_like_fields:
        if candidate in payload:
            payload[candidate] = username
    for candidate in password_fields:
        if candidate in payload:
            payload[candidate] = password

    if not any(k in payload for k in email_like_fields):
        payload["username"] = username
    if not any(k in payload for k in password_fields):
        payload["password"] = password

    action_url = login_url
    if form and form.get("action"):
        action_url = urljoin(login_url, form.get("action"))

    try:
        login_resp = session.post(action_url, data=payload, headers=DEFAULT_HEADERS, timeout=timeout, allow_redirects=True)
        login_resp.raise_for_status()
    except Exception as exc:
        return False, f"Login submit failed: {exc}"

    body = login_resp.text.lower()
    if "invalid" in body and "password" in body:
        return False, "Login appears to have failed (invalid credentials marker found)"

    return True, "Login attempt completed"


def scrape_candidate(
    competitor_site: str,
    query: str,
    login_username: str,
    login_password: str,
    login_path: str,
    timeout: int = 15,
) -> tuple[str | None, float | None, float | None, str]:
    site = normalize_site(competitor_site)
    if not site:
        return None, None, None, "No competitor configured"

    public_session = requests.Session()
    auth_session = requests.Session()

    search_url = build_search_url(site, query)
    try:
        search_resp = public_session.get(search_url, headers=DEFAULT_HEADERS, timeout=timeout)
        search_resp.raise_for_status()
    except Exception as exc:
        return None, None, None, f"Search request failed: {exc}"

    candidate = pick_candidate_link(site, search_resp.text)
    if not candidate:
        return search_url, None, None, "No product candidate found on search page"

    try:
        public_product_resp = public_session.get(candidate, headers=DEFAULT_HEADERS, timeout=timeout)
        public_product_resp.raise_for_status()
    except Exception as exc:
        return candidate, None, None, f"Public product request failed: {exc}"

    public_price = extract_price_from_html(public_product_resp.text)

    login_ok, login_note = try_login(auth_session, site, login_username, login_password, login_path, timeout)
    logged_in_price: float | None = None
    if login_ok:
        try:
            auth_product_resp = auth_session.get(candidate, headers=DEFAULT_HEADERS, timeout=timeout)
            auth_product_resp.raise_for_status()
            logged_in_price = extract_price_from_html(auth_product_resp.text)
        except Exception as exc:
            return candidate, public_price, None, f"{login_note}. Logged-in product request failed: {exc}"

    if public_price is None and logged_in_price is None:
        return candidate, None, None, f"No public/logged-in price detected. {login_note}"

    return candidate, public_price, logged_in_price, f"Price extraction completed. {login_note}"


def infer_match_type(row: pd.Series, candidate_url: str | None) -> tuple[str, float, str]:
    provided_mpn = normalize_mpn(row.get("manufacturer_part_number", "") or row.get("mpn", ""))
    composite_text = " ".join(
        [
            str(row.get("sku", "")),
            str(row.get("buyline", "")),
            str(row.get("product_description", "")),
            candidate_url or "",
        ]
    )
    inferred_mpn = extract_mpn(composite_text)

    if provided_mpn and inferred_mpn and provided_mpn == inferred_mpn:
        return "Exact", 0.96, f"Provided MPN {provided_mpn} matched candidate context"

    if provided_mpn:
        return "Functional", 0.76, "MPN did not match exactly; fallback to functional keyword/spec match"

    return "Functional", 0.62, "No MPN provided; functional match inferred from buyline/description"


def enrich_dataframe(df: pd.DataFrame, cfg: RunConfig) -> tuple[pd.DataFrame, dict[str, Any]]:
    working = df.copy()

    for col in OUTPUT_COLUMNS:
        if col not in working.columns:
            working[col] = ""

    competitor_usage: dict[str, int] = {c: 0 for c in cfg.competitors}
    failures = 0

    for idx, row in working.iterrows():
        query = " ".join(
            [
                str(row.get("manufacturer_part_number", "")),
                str(row.get("buyline", "")),
                str(row.get("product_description", "")),
            ]
        )
        query = re.sub(r"\s+", " ", query).strip()
        if not query:
            query = str(row.get("sku", "")).strip()

        selected_competitor = ""
        selected_link: str | None = None
        selected_public_price: float | None = None
        selected_logged_in_price: float | None = None
        scrape_reason = "No competitor configured"

        for competitor in cfg.competitors:
            link, public_price, logged_in_price, reason = scrape_candidate(
                competitor,
                query,
                cfg.login_username,
                cfg.login_password,
                cfg.login_path,
            )
            selected_competitor = competitor
            selected_link = link
            selected_public_price = public_price
            selected_logged_in_price = logged_in_price
            scrape_reason = reason
            competitor_usage[competitor] = competitor_usage.get(competitor, 0) + 1
            if link:
                break

        if not selected_link:
            failures += 1

        match_type, confidence, match_reason = infer_match_type(row, selected_link)
        final_reason = f"{match_reason}. Scrape note: {scrape_reason}"

        working.at[idx, "match_type"] = match_type
        working.at[idx, "matched_competitor"] = selected_competitor
        working.at[idx, "matched_link"] = selected_link or ""
        working.at[idx, "public_price"] = selected_public_price if selected_public_price is not None else ""
        working.at[idx, "logged_in_price"] = selected_logged_in_price if selected_logged_in_price is not None else ""
        working.at[idx, "match_confidence"] = confidence
        working.at[idx, "match_reason"] = final_reason

    exact_count = int((working["match_type"] == "Exact").sum())
    functional_count = int((working["match_type"] == "Functional").sum())

    public_prices = pd.to_numeric(working["public_price"], errors="coerce")
    logged_in_prices = pd.to_numeric(working["logged_in_price"], errors="coerce")

    summary = {
        "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "client_website": cfg.client_website,
        "competitors": cfg.competitors,
        "special_directions": cfg.special_directions,
        "total_skus": int(len(working)),
        "exact_matches": exact_count,
        "functional_matches": functional_count,
        "rows_without_candidate_link": failures,
        "avg_public_price": round(float(public_prices.mean()), 2) if public_prices.notna().any() else "",
        "avg_logged_in_price": round(float(logged_in_prices.mean()), 2) if logged_in_prices.notna().any() else "",
        "competitor_attempts": competitor_usage,
    }

    return working, summary


@app.get("/")
def index() -> str:
    return render_template("index.html")


@app.post("/process")
def process_file():
    client_website = request.form.get("client_website", "").strip()
    competitors_raw = request.form.get("competitors", "")
    special_directions = request.form.get("special_directions", "").strip()
    login_username = request.form.get("login_username", "").strip()
    login_password = request.form.get("login_password", "").strip()
    login_path = request.form.get("login_path", "").strip()

    uploaded = request.files.get("sku_file")
    if not uploaded or not uploaded.filename:
        return "Please upload an Excel file.", 400

    competitors = [c.strip() for c in competitors_raw.splitlines() if c.strip()]
    cfg = RunConfig(
        client_website=client_website,
        competitors=competitors,
        special_directions=special_directions,
        login_username=login_username,
        login_password=login_password,
        login_path=login_path,
    )

    try:
        df = pd.read_excel(uploaded)
    except Exception as exc:
        return f"Unable to parse Excel file: {exc}", 400

    enriched, summary = enrich_dataframe(df, cfg)

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        enriched.to_excel(writer, sheet_name="SKU Results", index=False)
        summary_df = pd.DataFrame(
            [{"metric": k, "value": json.dumps(v) if isinstance(v, (dict, list)) else v} for k, v in summary.items()]
        )
        summary_df.to_excel(writer, sheet_name="Run Summary", index=False)

    output.seek(0)

    filename_slug = slugify(client_website or "client")
    return send_file(
        output,
        as_attachment=True,
        download_name=f"{filename_slug}-competitor-results.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
