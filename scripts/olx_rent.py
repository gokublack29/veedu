#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Scrape Chennai house rentals from OLX and build a Leaflet map.

The listing page is server-rendered, but its data comes from OLX's own
relevance API (the same request the frontend makes). This talks to that
endpoint directly, so no browser is needed.

Run:  uv run scripts/olx_rent.py
Out:  data/chennai_rent.json, data/chennai_rent.csv, chennai_rent_map.html
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

CITY = "Chennai"
LOCATION_ID = "4059162"  # OLX location id for Chennai
CATEGORY_ID = "1723"  # For Rent: Houses & Apartments
PAGE_SIZE = 40
API_URL = "https://api.olx.in/relevance/v4/search"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36"
)

RENT_BANDS = [
    (10_000, "#2f6b4f", "Under ₹10k"),
    (20_000, "#2e628c", "₹10k to ₹20k"),
    (30_000, "#8a5a12", "₹20k to ₹30k"),
    (50_000, "#a94a16", "₹30k to ₹50k"),
    (None, "#96291f", "₹50k and up"),
]
MAP_RADIUS_KM = 40.0  # keep the map on Chennai; the data keeps outstation ads


def distance_km(lat: float, lon: float) -> float:
    """Great-circle distance from central Chennai."""
    center_lat, center_lon = 13.0827, 80.2707
    phi1, phi2 = math.radians(center_lat), math.radians(lat)
    delta_phi = math.radians(lat - center_lat)
    delta_lambda = math.radians(lon - center_lon)
    a = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def build_url(page: int) -> str:
    query = {
        "category": CATEGORY_ID,
        "facet_limit": "1000",
        "location": LOCATION_ID,
        "location_facet_limit": "40",
        "platform": "web-desktop",
        "sorting": "desc-creation",
        "clientId": "pwa",
        "clientVersion": "11.72.0",
        "lang": "en-IN",
        "pttEnabled": "true",
        "size": str(PAGE_SIZE),
        "page": str(page),
    }
    return f"{API_URL}?{urllib.parse.urlencode(query)}"


def fetch_json(url: str, attempts: int = 4) -> dict:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-IN,en;q=0.9",
            "Referer": "https://www.olx.in/chennai_g4059162/rent-apartments_c1723",
            # OLX's edge stalls plain urllib requests until these look like Chrome.
            "sec-ch-ua": '"Chromium";v="158", "Not:A-Brand";v="24", "Google Chrome";v="158"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-site",
            "Origin": "https://www.olx.in",
        },
    )
    delay = 1.0
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            last_error = error
            if error.code not in (429, 500, 502, 503, 504):
                raise
            retry_after = error.headers.get("Retry-After")
            wait = int(retry_after) if retry_after and retry_after.isdigit() else delay
        except (urllib.error.URLError, TimeoutError) as error:
            last_error = error
            wait = delay
        if attempt < attempts:
            print(f"    retry {attempt}/{attempts - 1} in {wait:.0f}s ({last_error})", file=sys.stderr)
            time.sleep(wait)
            delay *= 2
    raise RuntimeError(f"Request failed after {attempts} attempts: {url}") from last_error


def parameter(ad: dict, key: str) -> str | None:
    for item in ad.get("parameters") or []:
        if item.get("key") == key:
            return item.get("value_name") or item.get("formatted_value")
    return None


def walk_locations(values, found: dict[str, tuple[float, float]]) -> None:
    for value in values or []:
        name = value.get("name")
        lat, lon = value.get("latitude"), value.get("longitude")
        if name and lat is not None and lon is not None:
            found.setdefault(name, (float(lat), float(lon)))
        walk_locations(value.get("children"), found)


def locality_lookup(payload: dict) -> dict[str, tuple[float, float]]:
    """Lat/lon per locality from the search facets, used when an ad has none."""
    found: dict[str, tuple[float, float]] = {}
    for group in payload.get("metadata", {}).get("filters", []):
        if group.get("id") == "location":
            walk_locations(group.get("values"), found)
    return found


def resolve_coords(ad: dict, lookup: dict[str, tuple[float, float]]) -> tuple[float | None, float | None]:
    for location in ad.get("locations") or []:
        lat, lon = location.get("lat"), location.get("lon")
        if lat is not None and lon is not None:
            return float(lat), float(lon)
    resolved = ad.get("locations_resolved") or {}
    for key in ("SUBLOCALITY_LEVEL_1_name", "SUBLOCALITY_LEVEL_2_name", "ADMIN_LEVEL_3_name"):
        name = resolved.get(key)
        if name and name in lookup:
            return lookup[name]
    return None, None


def extract(ad: dict, lookup: dict[str, tuple[float, float]]) -> dict:
    price = (ad.get("price") or {}).get("value") or {}
    resolved = ad.get("locations_resolved") or {}
    lat, lon = resolve_coords(ad, lookup)
    images = ad.get("images") or []
    locality = (
        resolved.get("SUBLOCALITY_LEVEL_1_name")
        or resolved.get("SUBLOCALITY_LEVEL_2_name")
        or resolved.get("ADMIN_LEVEL_3_name")
        or ""
    )
    return {
        "id": str(ad.get("id") or ad.get("ad_id")),
        "title": (ad.get("title") or "").strip(),
        "rent": price.get("raw"),
        "rent_display": price.get("display") or "",
        "bhk": parameter(ad, "rooms"),
        "bathrooms": parameter(ad, "bathrooms"),
        "area_sqft": parameter(ad, "ft"),
        "property_type": parameter(ad, "type") or "",
        "furnishing": parameter(ad, "furnished") or "",
        "listed_by": parameter(ad, "listed_by") or "",
        "bachelors": parameter(ad, "bachelors") or "",
        "parking": parameter(ad, "carparking") or "",
        "floor": parameter(ad, "floorno") or "",
        "total_floors": parameter(ad, "totalfloors") or "",
        "facing": parameter(ad, "facing") or "",
        "locality": locality,
        "city": resolved.get("ADMIN_LEVEL_3_name") or CITY,
        "state": resolved.get("ADMIN_LEVEL_1_name") or "",
        "lat": lat,
        "lon": lon,
        "created_at": ad.get("created_at") or "",
        "seller": ad.get("user_name") or "",
        "seller_type": parameter(ad, "listed_by") or ad.get("user_type") or "",
        "status": (ad.get("status") or {}).get("status") or "",
        "url": f"https://www.olx.in/item/{ad.get('id') or ad.get('ad_id')}",
        "image": (images[0].get("url") if images else "") or "",
        "description": (ad.get("description") or "").strip(),
    }


def scrape(max_pages: int | None = None) -> list[dict]:
    ads: dict[str, dict] = {}
    lookup: dict[str, tuple[float, float]] = {}
    failed_pages: list[int] = []

    def absorb(page: int, payload: dict) -> list:
        lookup.update({k: v for k, v in locality_lookup(payload).items() if k not in lookup})
        data = payload.get("data") or []
        new = 0
        for ad in data:
            if (ad.get("status") or {}).get("status") != "active":
                continue
            record = extract(ad, lookup)
            if record["id"] not in ads:
                ads[record["id"]] = record
                new += 1
        print(
            f"  page {page}: {len(data)} ads, {new} new, {len(ads)} total",
            file=sys.stderr,
        )
        return data

    page = 1
    while True:
        if max_pages and page > max_pages:
            break
        if page > 200:  # safety stop; the API has ~78 pages
            break
        try:
            data = absorb(page, fetch_json(build_url(page)))
        except Exception as error:  # keep the pages that already worked
            print(f"  page {page}: {error}", file=sys.stderr)
            failed_pages.append(page)
            data = []
        if not data and page not in failed_pages:
            break
        page += 1
        time.sleep(0.35)

    # the edge drops the odd connection; one slow retry usually gets the page
    for page in list(failed_pages):
        try:
            absorb(page, fetch_json(build_url(page), attempts=6))
            failed_pages.remove(page)
        except Exception as error:
            print(f"  retry page {page}: {error}", file=sys.stderr)

    if failed_pages:
        print(f"  skipped pages: {failed_pages}", file=sys.stderr)

    records = list(ads.values())
    missing_coords = sum(1 for record in records if record["lat"] is None)
    print(
        f"  {len(records)} rentals, {missing_coords} without coordinates",
        file=sys.stderr,
    )
    return records


def write_outputs(records: list[dict], out_dir: str, data_dir: str | None = None) -> tuple[str, str, str]:
    from pathlib import Path

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    data = Path(data_dir) if data_dir else (out / "data" if out == Path(".") else out)
    data.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)

    json_path = data / "chennai_rent.json"
    payload = {
        "meta": {
            "city": CITY,
            "source": "https://www.olx.in/chennai_g4059162/rent-apartments_c1723",
            "scraped_at": now.isoformat(timespec="seconds"),
            "count": len(records),
            "note": "Coordinates are OLX locality pins, not exact addresses.",
        },
        "ads": records,
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    csv_path = data / "chennai_rent.csv"
    columns = [
        "id", "title", "rent", "rent_display", "bhk", "bathrooms", "area_sqft",
        "property_type", "furnishing", "listed_by", "bachelors", "parking", "floor",
        "total_floors", "facing", "locality", "city", "state", "lat", "lon",
        "created_at", "seller", "seller_type", "status", "url", "image", "description",
    ]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(records)

    map_path = out / "chennai_rent_map.html"
    map_path.write_text(render_map(records, now), encoding="utf-8")
    return str(json_path), str(csv_path), str(map_path)


def jitter(lat: float, lon: float, seed: str, meters: float = 110.0) -> tuple[float, float]:
    """Spread pins that share one locality centroid so they do not stack."""
    generator = random.Random(seed)
    angle = generator.random() * math.tau
    distance = math.sqrt(generator.random()) * meters
    delta_lat = distance * math.cos(angle) / 111_320
    delta_lon = distance * math.sin(angle) / (111_320 * math.cos(math.radians(lat)))
    return lat + delta_lat, lon + delta_lon


def rent_band(rent) -> str:
    if rent is None:
        return "Unknown"
    for limit, _, label in RENT_BANDS:
        if limit is None or rent <= limit:
            return label
    return RENT_BANDS[-1][2]



TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#f4efe3" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#15120e" media="(prefers-color-scheme: dark)">
<title>Chennai rentals, on one map</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='7' fill='%23a94a16'/><path d='M8 16 16 9l8 7v8a1 1 0 0 1-1 1h-5v-6h-4v6H9a1 1 0 0 1-1-1z' fill='%23f4efe3'/></svg>">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500..700&display=swap">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.css">
<style>
  :root {
    color-scheme: light dark;
    --paper: #f4efe3;
    --surface: #fbf8f0;
    --ink: #1a1510;
    --ink-2: #3d352c;
    --muted: #6a5f51;
    --line: #dfd6c4;
    --row-line: #e9e2d2;
    --hover: #ece5d6;
    --thumb: #cfc5b1;
    --grabber: #c4b9a4;
    --accent: #9d3d28;
    --map-bg: #e7e0d2;
    --serif: "Fraunces", "Iowan Old Style", Georgia, serif;
    --sans: "Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, sans-serif;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --paper: #15120e;
      --surface: #1d1913;
      --ink: #f1e9db;
      --ink-2: #d0c5b4;
      --muted: #a3957f;
      --line: #332c22;
      --row-line: #272119;
      --hover: #201b14;
      --thumb: #4a4135;
      --grabber: #4a4135;
      --accent: #e28a6e;
      --map-bg: #0f0e0c;
    }
  }
  * { box-sizing: border-box; }
  html, body { height: 100%; }
  body {
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font: 15px/1.45 var(--sans);
    -webkit-font-smoothing: antialiased;
  }
  button { font: inherit; color: inherit; }
  ::selection { background: color-mix(in srgb, var(--accent) 24%, transparent); }
  :focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 3px; }

  .shell { display: grid; grid-template-columns: 390px minmax(0, 1fr); height: 100dvh; }

  .panel {
    display: flex;
    flex-direction: column;
    min-height: 0;
    background: var(--paper);
    border-right: 1px solid var(--line);
    z-index: 600;
  }
  .panel-head { padding: 20px 20px 12px; }
  .title-row { display: flex; align-items: center; gap: 8px; }
  h1 {
    flex: 1;
    margin: 0;
    font-family: var(--serif);
    font-size: 31px;
    line-height: 1.02;
    letter-spacing: -.025em;
    font-weight: 600;
    text-wrap: balance;
  }
  .reset {
    display: none;
    height: 26px;
    padding: 0 9px;
    border: 1px solid var(--line);
    border-radius: 6px;
    background: transparent;
    color: var(--muted);
    font-size: 11.5px;
    cursor: pointer;
    flex: none;
  }
  body.has-filters .reset { display: inline-flex; align-items: center; }
  .reset:hover { color: var(--ink); border-color: var(--muted); }
  .sheet-toggle {
    display: none;
    place-items: center;
    width: 30px;
    height: 30px;
    border: 1px solid var(--line);
    border-radius: 7px;
    background: var(--surface);
    color: var(--ink);
    cursor: pointer;
    flex: none;
    position: relative;
  }
  .sheet-toggle::after { content: ""; position: absolute; inset: -7px; }
  .sheet-toggle svg { transition: transform .2s ease; }
  body.collapsed .sheet-toggle svg { transform: rotate(180deg); }
  .lede { margin: 7px 0 0; font-size: 12.5px; color: var(--muted); max-width: 34ch; }
  .meta { margin: 8px 0 0; color: var(--muted); font-size: 12.5px; font-variant-numeric: tabular-nums; }
  .meta strong { color: var(--ink); font-weight: 650; }
  .meta-sep { margin: 0 5px; color: var(--muted); }

  .filters { display: grid; gap: 14px; padding: 2px 20px 14px; }
  .search { position: relative; }
  .search svg { position: absolute; left: 12px; top: 50%; transform: translateY(-50%); color: var(--muted); pointer-events: none; }
  .search input {
    width: 100%;
    height: 44px;
    padding: 0 42px 0 37px;
    border: 1px solid var(--line);
    border-radius: 9px;
    background: var(--surface);
    color: var(--ink);
    font: inherit;
    font-size: 14px;
    appearance: none;
  }
  .search input::placeholder { color: var(--muted); opacity: 1; }
  .search input:focus {
    border-color: var(--accent);
    outline: none;
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 18%, transparent);
  }
  .search input::-webkit-search-decoration,
  .search input::-webkit-search-cancel-button { display: none; }
  .search .clear {
    position: absolute; right: 6px; top: 6px; width: 32px; height: 32px;
    border: 0; border-radius: 7px; background: transparent; color: var(--muted);
    display: none; cursor: pointer; font-size: 19px; line-height: 1;
  }
  .search .clear:hover { background: var(--hover); color: var(--ink); }
  .search.has-value .clear { display: block; }

  .group { display: grid; gap: 7px; }
  .group-head { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; min-height: 16px; }
  .group h2 {
    margin: 0;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: .13em;
    text-transform: uppercase;
    color: var(--muted);
  }
  .group-clear {
    border: 0; background: none; padding: 0;
    color: var(--accent); font-size: 11.5px; cursor: pointer;
    text-decoration: underline; text-underline-offset: 2px;
  }
  .group-clear:hover { color: var(--ink); }

  .ribbon { display: flex; gap: 2px; height: 9px; border-radius: 3px; background: var(--line); overflow: hidden; }
  .ribbon-seg { flex: 0 1 0; min-width: 0; transition: flex-grow .25s ease; }

  .legend { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
  .band {
    display: flex; align-items: center; gap: 7px;
    height: 31px; padding: 0 9px;
    border: 1px solid var(--line); border-radius: 7px;
    background: transparent; color: var(--ink-2);
    font-size: 12px; text-align: left; cursor: pointer; min-width: 0;
  }
  .band:hover { background: var(--hover); }
  .band[aria-pressed="true"] { background: var(--ink); border-color: var(--ink); color: var(--paper); }
  .band:disabled { opacity: .4; cursor: default; background: transparent; color: var(--muted); }
  .band .dot { width: 7px; height: 7px; border-radius: 50%; flex: none; }
  .band-label { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .band-count {
    margin-left: auto;
    font-size: 11.5px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }
  .band[aria-pressed="true"] .band-count { color: color-mix(in srgb, var(--paper) 72%, transparent); }

  .chips { display: flex; gap: 6px; flex-wrap: wrap; }
  .chip {
    height: 30px; padding: 0 10px;
    border: 1px solid var(--line); border-radius: 7px;
    background: transparent; color: var(--ink-2);
    font-size: 12px; cursor: pointer; white-space: nowrap;
  }
  .chip:hover { background: var(--hover); }
  .chip[aria-pressed="true"] { background: var(--ink); border-color: var(--ink); color: var(--paper); }

  .list-head {
    display: flex; justify-content: space-between; align-items: center; gap: 10px;
    padding: 10px 20px 7px;
    border-top: 1px solid var(--line);
    color: var(--muted);
    font-size: 10px; font-weight: 600; letter-spacing: .12em; text-transform: uppercase;
  }
  .list-head .head-right,
  .list-head .back,
  .list-head .head-loc { letter-spacing: 0; text-transform: none; }
  .list-head .head-right { font-size: 11.5px; font-weight: 400; }
  .list-head button.head-right {
    border: 0; background: none; padding: 0; color: var(--accent);
    font-size: 11.5px; cursor: pointer; text-decoration: underline; text-underline-offset: 2px;
  }
  .list-head .back {
    border: 0; background: none; padding: 0; cursor: pointer;
    color: var(--ink); font-size: 12px; font-weight: 500;
    display: inline-flex; align-items: center; gap: 2px;
  }
  .list-head .back:hover { text-decoration: underline; text-underline-offset: 3px; }
  .head-loc {
    max-width: 190px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
    color: var(--ink); font-size: 12px; font-weight: 500;
  }

  .list {
    flex: 1; min-height: 0; overflow: auto; overscroll-behavior: contain;
    padding-bottom: 4px;
    scrollbar-width: thin; scrollbar-color: var(--thumb) transparent;
  }
  .list::-webkit-scrollbar { width: 10px; }
  .list::-webkit-scrollbar-thumb { background: var(--thumb); border-radius: 9px; border: 3px solid var(--paper); }
  .list::-webkit-scrollbar-track { background: transparent; }

  .row {
    display: flex; align-items: center; gap: 8px; width: 100%;
    height: 38px; padding: 0 20px;
    border: 0; border-bottom: 1px solid var(--row-line);
    background: transparent; text-align: left; cursor: pointer;
  }
  .row:hover { background: var(--hover); }
  .row-dot { width: 7px; height: 7px; border-radius: 50%; flex: none; }
  .row-name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; }
  .row-count { font-size: 12px; color: var(--muted); font-variant-numeric: tabular-nums; }

  .ad {
    display: grid; gap: 3px; width: 100%;
    padding: 9px 20px 10px;
    border: 0; border-bottom: 1px solid var(--row-line);
    background: transparent; text-align: left; cursor: pointer;
  }
  .ad:hover { background: var(--hover); }
  .ad-top { display: flex; align-items: center; gap: 7px; }
  .ad-dot { width: 6px; height: 6px; border-radius: 50%; flex: none; }
  .ad-rent { font-size: 14.5px; font-weight: 650; letter-spacing: -.01em; font-variant-numeric: tabular-nums; }
  .ad-meta { margin-left: auto; color: var(--muted); font-size: 11.5px; white-space: nowrap; font-variant-numeric: tabular-nums; }
  .ad-title {
    font-size: 12px; color: var(--ink-2);
    padding-left: 13px;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }

  .empty { display: grid; gap: 12px; justify-items: start; padding: 26px 20px; color: var(--muted); font-size: 13px; }
  .empty p { margin: 0; max-width: 30ch; }
  .empty button {
    height: 32px; padding: 0 12px;
    border: 1px solid var(--line); border-radius: 7px;
    background: var(--surface); color: var(--ink); cursor: pointer; font-size: 12.5px;
  }
  .empty button:hover { background: var(--hover); }

  .panel-foot {
    padding: 10px 20px 12px; border-top: 1px solid var(--line);
    color: var(--muted); font-size: 11px; line-height: 1.45;
  }
  .panel-foot p { margin: 0; }
  .foot-more { margin-top: 2px !important; }

  .map-wrap { position: relative; min-width: 0; }
  #map { position: absolute; inset: 0; background: var(--map-bg); }
  .basemap {
    position: absolute; top: 16px; right: 16px; z-index: 500;
    display: flex; gap: 2px; padding: 3px;
    background: var(--surface); border: 1px solid var(--line); border-radius: 9px;
    box-shadow: 0 2px 10px rgba(18, 13, 8, .16);
  }
  .basemap button {
    height: 28px; padding: 0 10px;
    border: 0; border-radius: 6px; background: transparent;
    color: var(--ink-2); font-size: 12px; cursor: pointer;
  }
  .basemap button:hover { background: var(--hover); }
  .basemap button[aria-pressed="true"] { background: var(--ink); color: var(--paper); }

  .leaflet-container { font: 13px/1.4 var(--sans); background: var(--map-bg); }
  .leaflet-control-zoom { border: 0 !important; box-shadow: none !important; margin: 0 16px 16px 0 !important; }
  .leaflet-control-zoom a {
    width: 34px; height: 34px; line-height: 32px;
    background: var(--surface); color: var(--ink);
    border: 1px solid var(--line) !important;
    box-shadow: 0 2px 10px rgba(18, 13, 8, .16);
  }
  .leaflet-control-zoom a:first-child { border-radius: 8px 8px 0 0; }
  .leaflet-control-zoom a:last-child { border-radius: 0 0 8px 8px; border-top: 0 !important; }
  .leaflet-control-zoom a:hover { background: var(--hover); }
  .leaflet-popup-content-wrapper {
    border-radius: 11px; background: var(--surface); color: var(--ink);
    box-shadow: 0 4px 10px rgba(18, 13, 8, .14), 0 18px 40px rgba(18, 13, 8, .22);
  }
  .leaflet-popup-content { margin: 14px 16px; line-height: 1.4; }
  .leaflet-popup-tip { background: var(--surface); box-shadow: none; }
  .leaflet-container a.leaflet-popup-close-button { color: var(--muted); top: 6px; right: 6px; }
  .leaflet-container a.leaflet-popup-close-button:hover { color: var(--ink); }
  .pop-rent { font-size: 20px; font-weight: 650; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
  .pop-title { margin-top: 3px; font-weight: 600; font-size: 13px; line-height: 1.35; }
  .pop-meta { margin-top: 4px; color: var(--ink-2); font-size: 12px; }
  .pop-loc { margin-top: 5px; display: flex; align-items: center; gap: 6px; color: var(--ink-2); font-size: 12px; }
  .pop-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .pop-foot { margin-top: 10px; display: flex; justify-content: space-between; align-items: center; gap: 16px; font-size: 11.5px; }
  .pop-foot a { color: var(--accent); font-weight: 650; text-decoration: none; }
  .pop-foot a:hover { text-decoration: underline; text-underline-offset: 2px; }
  .pop-foot span { color: var(--muted); }

  .cluster-wrap { background: none !important; border: 0 !important; }
  .cluster-icon {
    display: grid; place-items: center;
    border-radius: 50%; border: 2px solid #fbf8f0;
    color: #fbf8f0; font-weight: 650; font-size: 12px;
    font-variant-numeric: tabular-nums; letter-spacing: -.01em;
    box-shadow: 0 2px 10px rgba(18, 13, 8, .35);
  }

  .sheet-grab { display: none; }

  /* The old Esri street raster stays light; invert it for dark chrome. */
  @media (prefers-color-scheme: dark) {
    body[data-basemap="street"] .leaflet-tile-pane {
      filter: invert(1) hue-rotate(180deg) brightness(.82) contrast(.9) saturate(.6);
    }
  }

  @media (prefers-reduced-motion: no-preference) {
    .chip, .band { transition: background .15s ease, color .15s ease, border-color .15s ease; }
  }
  @media (prefers-reduced-motion: reduce) {
    .panel, .sheet-toggle svg, .ribbon-seg { transition: none !important; }
  }

  @media (max-width: 1100px) {
    .shell { grid-template-columns: 360px minmax(0, 1fr); }
  }

  @media (max-width: 760px) {
    .shell { display: block; height: 100dvh; }
    .map-wrap { position: absolute; inset: 0; }
    .panel {
      position: fixed; left: 0; right: 0; bottom: 0; height: 62dvh;
      border-right: 0; border-top: 1px solid var(--line);
      border-radius: 16px 16px 0 0;
      box-shadow: 0 -2px 12px rgba(18, 13, 8, .12), 0 -18px 44px rgba(18, 13, 8, .18);
      transition: height .26s cubic-bezier(.22, .61, .36, 1);
    }
    body.collapsed .panel { height: 104px; }
    body.collapsed .filters,
    body.collapsed .list-head,
    body.collapsed .list,
    body.collapsed .panel-foot { display: none; }
    .sheet-grab {
      display: block; position: relative; width: 100%; height: 16px;
      border: 0; background: none; padding: 0; cursor: pointer;
    }
    .sheet-grab::before {
      content: ""; position: absolute; left: 50%; top: 6px; transform: translateX(-50%);
      width: 34px; height: 4px; border-radius: 99px; background: var(--grabber);
    }
    .panel-head { padding: 2px 16px 10px; }
    h1 { font-size: 26px; }
    .lede { display: none; }
    .meta { margin-top: 5px; font-size: 12px; }
    .sheet-toggle { display: grid; }
    .reset { height: 28px; }
    .filters { padding: 0 16px 10px; gap: 9px; }
    .group { gap: 6px; }
    .group-head, .ribbon { display: none; }
    .rent-group .group-head { display: flex; }
    .legend {
      display: flex; flex-wrap: nowrap; gap: 4px;
      overflow-x: auto; scrollbar-width: none;
      padding-right: 0;
      mask-image: linear-gradient(to right, #000 calc(100% - 18px), transparent);
      -webkit-mask-image: linear-gradient(to right, #000 calc(100% - 18px), transparent);
    }
    .legend::-webkit-scrollbar { display: none; }
    .legend .cur { display: none; }
    .band { height: 31px; padding: 0 7px; font-size: 11.5px; gap: 5px; flex: none; }
    .band .dot { width: 6px; height: 6px; }
    .band-count { display: none; }
    .chips { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; }
    .chips::-webkit-scrollbar { display: none; }
    .chip { flex: none; }
    .list-head { padding: 10px 16px 7px; }
    .row { height: 44px; padding: 0 16px; }
    .ad { min-height: 56px; padding: 10px 16px 11px; }
    .panel-foot { padding: 8px 16px 10px; font-size: 11px; }
    .foot-more { display: none; }
    .basemap { top: 12px; right: 12px; }
    .leaflet-control-zoom { display: none; }
  }
</style>
</head>
<body>
<div class="shell">
  <aside class="panel" aria-label="Chennai rentals">
    <header class="panel-head">
      <button class="sheet-grab" id="sheetGrab" type="button" aria-label="Show or hide the list"></button>
      <div class="title-row">
        <h1>Chennai rentals</h1>
        <button class="reset" id="resetAll" type="button">Reset</button>
        <button class="sheet-toggle" id="sheetToggle" type="button" aria-expanded="true" aria-label="Hide the list">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"></path></svg>
        </button>
      </div>
      <p class="lede">Every Chennai rental on OLX, mapped.</p>
      <p class="meta"><span id="stats" aria-live="polite"><strong>__PLOTTED__</strong> of __TOTAL__ ads</span><span class="meta-sep">&middot;</span><span>__SNAPSHOT__</span></p>
    </header>
    <div class="filters">
      <div class="search" id="searchWrap">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="m16.5 16.5 4 4"></path></svg>
        <input id="q" type="search" placeholder="Search a locality" aria-label="Search a locality" autocomplete="off" spellcheck="false">
        <button class="clear" id="clearQ" type="button" aria-label="Clear search">&times;</button>
      </div>
      <section class="group rent-group" aria-labelledby="rentLabel">
        <div class="group-head">
          <h2 id="rentLabel">Monthly rent</h2>
          <button class="group-clear" id="clearBand" type="button" hidden>Clear</button>
        </div>
        <div class="ribbon" id="ribbon" aria-hidden="true"></div>
        <div class="legend" id="rent" role="group" aria-label="Monthly rent"></div>
      </section>
      <section class="group" aria-labelledby="bhkLabel">
        <div class="group-head"><h2 id="bhkLabel">Bedrooms</h2></div>
        <div class="chips" id="bhk" role="group" aria-label="Bedrooms"></div>
      </section>
    </div>
    <div class="list-head" id="listHead"><span>__AREAS__ areas</span><span>Ads</span></div>
    <div class="list" id="list"></div>
    <footer class="panel-foot">
      <p>Pins mark OLX locality centres, not house addresses. __OUTSIDE__ ads beyond 40 km are in the CSV.</p>
      <p class="foot-more">Tiles &copy; Esri &middot; Snapshot __UPDATED__</p>
    </footer>
  </aside>
  <main class="map-wrap">
    <div id="map"></div>
    <div class="basemap" role="group" aria-label="Basemap">
      <button type="button" data-map="street" aria-pressed="true">Map</button>
      <button type="button" data-map="satellite" aria-pressed="false">Satellite</button>
    </div>
  </main>
</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://unpkg.com/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js"></script>
<script>
const ADS = __DATA__;
const BANDS = __BANDS__;
const TOTAL = __TOTAL__;
const colorOf = Object.fromEntries(BANDS);
const UNKNOWN_COLOR = "#6a5f51";
const PAPER = "#fbf8f0";
const REDUCE = matchMedia("(prefers-reduced-motion: reduce)").matches;
const fmt = n => Number(n).toLocaleString("en-IN");
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const norm = s => String(s ?? "").toLowerCase().replace(/[^a-z0-9]/g, "").replace(/y/g, "i");
const bandColor = ad => colorOf[ad.band] || UNKNOWN_COLOR;

const map = L.map("map", { preferCanvas: true, zoomControl: false, attributionControl: false, maxZoom: 17 }).setView([13.06, 80.24], 11);
L.control.zoom({ position: "bottomright" }).addTo(map);

const street = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}", {
  maxZoom: 19,
  // Esri has no z18+ street tiles for Chennai and answers with a blank image.
  maxNativeZoom: 17
});
const satellite = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { maxZoom: 19 });
street.addTo(map);
document.body.dataset.basemap = "street";

const clusters = L.markerClusterGroup({
  chunkedLoading: true,
  maxClusterRadius: 44,
  showCoverageOnHover: false,
  iconCreateFunction(cluster) {
    const tally = new Map();
    for (const marker of cluster.getAllChildMarkers()) {
      const band = marker.ad.band;
      tally.set(band, (tally.get(band) || 0) + 1);
    }
    let top = "";
    let topCount = -1;
    for (const [band, count] of tally) {
      if (count > topCount) { top = band; topCount = count; }
    }
    const count = cluster.getChildCount();
    const size = count < 10 ? 32 : count < 100 ? 38 : count < 600 ? 46 : 54;
    return L.divIcon({
      className: "cluster-wrap",
      html: '<span class="cluster-icon" style="width:' + size + "px;height:" + size + "px;background:" +
        (colorOf[top] || UNKNOWN_COLOR) + '">' + fmt(count) + "</span>",
      iconSize: [size, size],
      iconAnchor: [size / 2, size / 2]
    });
  }
});
map.addLayer(clusters);

function popupHtml(ad) {
  const meta = [ad.bhk ? ad.bhk + " BHK" : "", ad.area ? fmt(ad.area) + " sqft" : "", ad.furnishing, ad.type]
    .filter(Boolean).join(" \\u00b7 ");
  const when = ad.created ? new Date(ad.created).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "";
  return '<div class="pop-rent">' + esc(ad.rent_display || "Rent not listed") + "</div>" +
    '<div class="pop-title">' + esc(ad.title) + "</div>" +
    '<div class="pop-meta">' + esc(meta) + "</div>" +
    '<div class="pop-loc"><span class="pop-dot" style="background:' + bandColor(ad) + '"></span>' + esc(ad.locality) + "</div>" +
    '<div class="pop-foot"><a href="' + esc(ad.url) + '" target="_blank" rel="noopener">View on OLX</a><span>' + esc(when) + "</span></div>";
}

const entries = ADS.map(ad => {
  const marker = L.circleMarker([ad.lat, ad.lon], {
    radius: 5.5, weight: 1.5, color: PAPER, fillColor: bandColor(ad), fillOpacity: 1
  });
  marker.ad = ad;
  marker.bindPopup(popupHtml(ad), { maxWidth: 300, minWidth: 220 });
  marker.bindTooltip((ad.rent_display || "Rent not listed") + " \\u00b7 " + ad.locality, { direction: "top", offset: [0, -7] });
  return { ad, marker };
});

const state = { q: "", bhk: "", band: "", loc: "" };
const $ = sel => document.querySelector(sel);
const listEl = $("#list");
const headEl = $("#listHead");
const statsEl = $("#stats");
const searchWrap = $("#searchWrap");
const qInput = $("#q");
const resetBtn = $("#resetAll");
const clearBandBtn = $("#clearBand");
const rentEl = $("#rent");
const ribbonEl = $("#ribbon");
const sheetToggle = $("#sheetToggle");

const SHORT = new Map([
  ["Under \\u20b910k", "Under \\u20b910k"],
  ["\\u20b910k to \\u20b920k", "\\u20b910k\\u201320k"],
  ["\\u20b920k to \\u20b930k", "\\u20b920k\\u201330k"],
  ["\\u20b930k to \\u20b950k", "\\u20b930k\\u201350k"],
  ["\\u20b950k and up", "\\u20b950k+"],
  ["Price not listed", "No price"]
]);

const bandRefs = BANDS.map(([label, color]) => {
  const seg = document.createElement("span");
  seg.className = "ribbon-seg";
  seg.style.background = color;
  ribbonEl.append(seg);

  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "band";
  btn.dataset.value = label;
  btn.setAttribute("aria-pressed", "false");

  const dot = document.createElement("span");
  dot.className = "dot";
  dot.style.background = color;
  const name = document.createElement("span");
  name.className = "band-label";
  const short = SHORT.get(label) || label;
  const at = short.indexOf("\u20b9");
  if (at === -1) {
    name.textContent = short;
  } else {
    name.textContent = short.slice(0, at);
    const cur = document.createElement("span");
    cur.className = "cur";
    cur.textContent = "\u20b9";
    name.append(cur, document.createTextNode(short.slice(at + 1)));
  }
  const count = document.createElement("span");
  count.className = "band-count";
  count.textContent = "0";
  btn.append(dot, name, count);
  rentEl.append(btn);

  return { label, seg, btn, count };
});

const bhkChips = [["", "Any"], ["1", "1 BHK"], ["2", "2 BHK"], ["3", "3 BHK"], ["4", "4+ BHK"]];
$("#bhk").innerHTML = bhkChips.map(([value, label]) =>
  '<button type="button" class="chip" data-value="' + value + '" aria-pressed="false" aria-label="' +
  (value === "" ? "Any bedrooms" : value === "4" ? "4 or more bedrooms" : value + " bedroom") + '">' + label + "</button>").join("");

function matchesBhk(ad) {
  if (!state.bhk) return true;
  const beds = parseInt(ad.bhk, 10);
  if (!beds) return false;
  return state.bhk === "4" ? beds >= 4 : beds === parseInt(state.bhk, 10);
}

function matchesQuery(ad, query = norm(state.q)) {
  return !query || norm(ad.locality).includes(query);
}

function filtered() {
  const query = norm(state.q);
  return entries.filter(({ ad }) =>
    matchesBhk(ad) &&
    (!state.band || ad.band === state.band) &&
    matchesQuery(ad, query) &&
    (!state.loc || ad.locality === state.loc));
}

function rentPool() {
  const query = norm(state.q);
  return entries.filter(({ ad }) =>
    matchesBhk(ad) &&
    matchesQuery(ad, query) &&
    (!state.loc || ad.locality === state.loc));
}

function areaAggregates() {
  const areas = new Map();
  for (const { ad } of entries) {
    if (!ad.locality || !matchesBhk(ad) || (state.band && ad.band !== state.band)) continue;
    let area = areas.get(ad.locality);
    if (!area) {
      area = { name: ad.locality, count: 0, bands: new Map() };
      areas.set(ad.locality, area);
    }
    area.count += 1;
    area.bands.set(ad.band, (area.bands.get(ad.band) || 0) + 1);
  }
  return [...areas.values()].map(area => {
    let color = UNKNOWN_COLOR;
    let top = -1;
    for (const [band, count] of area.bands) {
      if (count > top) { color = colorOf[band] || UNKNOWN_COLOR; top = count; }
    }
    return { name: area.name, count: area.count, color };
  });
}

function emptyHtml(message, action) {
  const label = action === "data-clear-search" ? "Clear search" : "Clear filters";
  return '<div class="empty"><p>' + esc(message) + '</p><button type="button" ' + action + ">" + label + "</button></div>";
}

function syncSearch() {
  searchWrap.classList.toggle("has-value", qInput.value.length > 0);
}

function renderIndex() {
  const query = norm(state.q);
  let areas = areaAggregates();
  if (query) {
    areas = areas.filter(area => norm(area.name).includes(query));
    areas.sort((a, b) =>
      (Number(norm(b.name).startsWith(query)) - Number(norm(a.name).startsWith(query))) ||
      b.count - a.count ||
      a.name.localeCompare(b.name));
    headEl.innerHTML = '<span>' + fmt(areas.length) + (areas.length === 1 ? " area matches" : " areas match") +
      '</span><button type="button" class="head-right" data-clear-search>Clear</button>';
  } else {
    areas.sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
    headEl.innerHTML = "<span>" + fmt(areas.length) + " areas</span><span>Ads</span>";
  }
  if (!areas.length) {
    listEl.innerHTML = emptyHtml(
      query ? 'No area matches \\u201c' + state.q.trim() + '\\u201d.' : "No ads match these filters.",
      query ? "data-clear-search" : "data-reset");
    return;
  }
  listEl.innerHTML = areas.map(area =>
    '<button type="button" class="row" data-loc="' + esc(area.name) + '">' +
    '<span class="row-dot" style="background:' + area.color + '"></span>' +
    '<span class="row-name">' + esc(area.name) + '</span>' +
    '<span class="row-count">' + fmt(area.count) + "</span></button>").join("");
}

function renderAds(shown) {
  headEl.innerHTML = '<button type="button" class="back" id="backAll">' +
    '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"></path></svg>' +
    'All areas</button><span class="head-loc">' + esc(state.loc) + "</span>";
  if (!shown.length) {
    listEl.innerHTML = emptyHtml("No ads in " + state.loc + " match these filters.", "data-reset");
    return;
  }
  const ads = shown.map(({ ad }) => ad).sort((a, b) => (a.rent ?? 1e12) - (b.rent ?? 1e12));
  listEl.innerHTML = ads.map(ad => {
    const meta = [ad.bhk ? ad.bhk + " BHK" : "", ad.area ? fmt(ad.area) + " sqft" : ""].filter(Boolean).join(" \\u00b7 ");
    return '<button type="button" class="ad" data-id="' + esc(ad.id) + '">' +
      '<span class="ad-top"><span class="ad-dot" style="background:' + bandColor(ad) + '"></span>' +
      '<span class="ad-rent">' + esc(ad.rent_display || "Rent not listed") + "</span>" +
      '<span class="ad-meta">' + esc(meta) + "</span></span>" +
      '<span class="ad-title">' + esc(ad.title) + "</span></button>";
  }).join("");
}

function updateStats(shown) {
  const count = "<strong>" + fmt(shown.length) + "</strong>";
  statsEl.innerHTML = state.loc
    ? count + " ads in " + esc(state.loc)
    : count + " of " + fmt(TOTAL) + " ads";
  const active = !!(state.q.trim() || state.bhk || state.band || state.loc);
  document.body.classList.toggle("has-filters", active);
  resetBtn.hidden = !active;
}

function updateRent(pool) {
  const counts = new Map();
  for (const { ad } of pool) counts.set(ad.band, (counts.get(ad.band) || 0) + 1);
  for (const ref of bandRefs) {
    const count = counts.get(ref.label) || 0;
    const pressed = state.band === ref.label;
    const label = SHORT.get(ref.label) || ref.label;
    ref.count.textContent = fmt(count);
    ref.seg.style.flexGrow = String(count);
    ref.seg.hidden = count === 0;
    ref.seg.title = label + " \\u00b7 " + fmt(count) + (count === 1 ? " ad" : " ads");
    ref.btn.setAttribute("aria-pressed", String(pressed));
    ref.btn.disabled = count === 0 && !pressed;
    ref.btn.setAttribute("aria-label", label + ", " + fmt(count) + (count === 1 ? " ad" : " ads"));
  }
  clearBandBtn.hidden = !state.band;
}

function syncBhk() {
  for (const btn of document.querySelectorAll("#bhk .chip")) {
    btn.setAttribute("aria-pressed", String((btn.dataset.value || "") === state.bhk));
  }
}

function render() {
  const shown = filtered();
  clusters.clearLayers();
  clusters.addLayers(shown.map(entry => entry.marker));
  updateStats(shown);
  updateRent(rentPool());
  syncBhk();
  if (state.loc) renderAds(shown); else renderIndex();
  listEl.scrollTop = 0;
}

function padBottom() {
  if (window.innerWidth > 760) return 32;
  const panel = document.querySelector(".panel");
  const height = panel ? panel.getBoundingClientRect().height : window.innerHeight * 0.62;
  return Math.round(height + 14);
}

function fitTo(shown, maxZoom = 14) {
  if (!shown.length) return;
  const bounds = L.latLngBounds(shown.map(({ ad }) => [ad.lat, ad.lon]));
  map.flyToBounds(bounds, {
    paddingTopLeft: [32, 32],
    paddingBottomRight: [32, padBottom()],
    maxZoom,
    duration: REDUCE ? 0 : 0.6
  });
}

function homeBounds() {
  const core = entries.filter(({ ad }) =>
    Math.hypot((ad.lat - 13.0827) * 110.6, (ad.lon - 80.2707) * 102.4) <= 15);
  return L.latLngBounds((core.length ? core : entries).map(({ ad }) => [ad.lat, ad.lon]));
}

function fitHome(fly) {
  const options = {
    paddingTopLeft: [32, 32],
    paddingBottomRight: [32, padBottom()],
    maxZoom: 13,
    duration: REDUCE ? 0 : 0.7
  };
  if (fly) map.flyToBounds(homeBounds(), options);
  else map.fitBounds(homeBounds(), options);
}

function selectLocality(name) {
  if (!name || state.loc === name) return;
  state.loc = name;
  state.q = "";
  qInput.value = "";
  syncSearch();
  render();
  fitTo(filtered(), 14);
  const first = listEl.querySelector(".ad");
  if (first) first.focus({ preventScroll: true });
}

function backToIndex() {
  state.loc = "";
  render();
  fitHome(true);
  const first = listEl.querySelector(".row");
  if (first) first.focus({ preventScroll: true });
}

function clearSearch() {
  state.q = "";
  qInput.value = "";
  syncSearch();
  render();
  fitHome(true);
  qInput.focus();
}

function resetAll() {
  state.q = "";
  state.bhk = "";
  state.band = "";
  state.loc = "";
  qInput.value = "";
  syncSearch();
  render();
  fitHome(true);
  const first = listEl.querySelector(".row");
  if (first) first.focus({ preventScroll: true });
}

function setSheet(collapsed) {
  document.body.classList.toggle("collapsed", collapsed);
  sheetToggle.setAttribute("aria-expanded", String(!collapsed));
  sheetToggle.setAttribute("aria-label", collapsed ? "Show the list" : "Hide the list");
}

function openAd(id) {
  const entry = entries.find(item => item.ad.id === id);
  if (!entry) return;
  if (window.innerWidth <= 760) setSheet(true);
  clusters.zoomToShowLayer(entry.marker, () => entry.marker.openPopup());
}

rentEl.addEventListener("click", event => {
  const btn = event.target.closest("button[data-value]");
  if (!btn || btn.disabled) return;
  const value = btn.dataset.value || "";
  state.band = state.band === value ? "" : value;
  render();
  fitTo(filtered(), 14);
});

$("#bhk").addEventListener("click", event => {
  const btn = event.target.closest("button[data-value]");
  if (!btn) return;
  const value = btn.dataset.value || "";
  state.bhk = state.bhk === value ? "" : value;
  render();
  fitTo(filtered(), 14);
});

clearBandBtn.addEventListener("click", () => {
  state.band = "";
  render();
  fitTo(filtered(), 14);
});

let fitTimer = 0;
qInput.addEventListener("input", () => {
  state.q = qInput.value;
  if (state.loc) state.loc = "";
  syncSearch();
  render();
  clearTimeout(fitTimer);
  if (state.q.trim()) {
    fitTimer = setTimeout(() => fitTo(filtered(), 13), 380);
  } else {
    fitHome(true);
  }
});
qInput.addEventListener("keydown", event => {
  if (event.key === "Enter") {
    const first = listEl.querySelector(".row");
    if (first) {
      event.preventDefault();
      selectLocality(first.dataset.loc);
    }
  } else if (event.key === "Escape") {
    if (qInput.value) {
      event.preventDefault();
      clearSearch();
    }
  } else if (event.key === "ArrowDown") {
    const first = listEl.querySelector(".row, .ad");
    if (first) {
      event.preventDefault();
      first.focus();
    }
  }
});
$("#clearQ").addEventListener("click", clearSearch);

listEl.addEventListener("click", event => {
  if (event.target.closest("[data-clear-search]")) { clearSearch(); return; }
  if (event.target.closest("[data-reset]")) { resetAll(); return; }
  const row = event.target.closest(".row");
  if (row) { selectLocality(row.dataset.loc); return; }
  const ad = event.target.closest(".ad");
  if (ad) openAd(ad.dataset.id);
});
headEl.addEventListener("click", event => {
  if (event.target.closest("#backAll")) backToIndex();
});
resetBtn.addEventListener("click", resetAll);

sheetToggle.addEventListener("click", () => {
  setSheet(!document.body.classList.contains("collapsed"));
});
$("#sheetGrab").addEventListener("click", () => {
  setSheet(!document.body.classList.contains("collapsed"));
});

const mapButtons = [...document.querySelectorAll("[data-map]")];
function setBasemap(name) {
  if (name === "satellite") {
    map.removeLayer(street);
    satellite.addTo(map);
  } else {
    map.removeLayer(satellite);
    street.addTo(map);
  }
  document.body.dataset.basemap = name;
  for (const btn of mapButtons) {
    btn.setAttribute("aria-pressed", String(btn.dataset.map === name));
  }
}
for (const btn of mapButtons) {
  btn.addEventListener("click", () => setBasemap(btn.dataset.map));
}

render();
fitHome(false);
window.__map = map;
window.__entries = entries;
window.__ui = { state, filtered, render, selectLocality, clearSearch, resetAll, setSheet };
</script>
</body>
</html>
"""


def render_map(records: list[dict], now: datetime) -> str:
    points = []
    outside = 0
    for record in records:
        if record["lat"] is None or record["lon"] is None:
            continue
        if distance_km(record["lat"], record["lon"]) > MAP_RADIUS_KM:
            outside += 1
            continue
        lat, lon = jitter(record["lat"], record["lon"], record["id"])
        points.append(
            {
                "id": record["id"],
                "title": record["title"],
                "rent": record["rent"],
                "rent_display": record["rent_display"],
                "bhk": record["bhk"],
                "area": record["area_sqft"],
                "type": record["property_type"],
                "furnishing": record["furnishing"],
                "locality": record["locality"],
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "url": record["url"],
                "created": record["created_at"][:10],
                "band": rent_band(record["rent"]),
            }
        )

    data = json.dumps(points, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    bands = [[label, color] for _, color, label in RENT_BANDS]
    if any(point["band"] == "Unknown" for point in points):
        bands.append(["Price not listed", "#6a5f51"])
    areas = len({point["locality"] for point in points if point["locality"]})

    html = TEMPLATE
    for key, value in {
        "__BANDS__": json.dumps(bands, ensure_ascii=False),
        "__TOTAL__": str(len(records)),
        "__PLOTTED__": f"{len(points):,}",
        "__AREAS__": f"{areas:,}",
        "__OUTSIDE__": str(outside),
        "__SNAPSHOT__": now.strftime("%d %b %Y"),
        "__UPDATED__": now.strftime("%d %b %Y, %H:%M UTC"),
    }.items():
        html = html.replace(key, value)
    return html.replace("__DATA__", data)


def main() -> None:
    parser = argparse.ArgumentParser(description="Scrape Chennai rentals from OLX and build a map.")
    parser.add_argument("--max-pages", type=int, default=None, help="stop after N API pages (for testing)")
    parser.add_argument("--out-dir", default=".", help="where to write the HTML map (default: .)")
    parser.add_argument("--data-dir", default=None, help="where to write JSON and CSV (default: data/ when out-dir is .)")
    args = parser.parse_args()

    started = time.time()
    print(f"Fetching houses and apartments for rent in {CITY}...")
    records = scrape(args.max_pages)
    json_path, csv_path, map_path = write_outputs(records, args.out_dir, args.data_dir)
    elapsed = time.time() - started
    print(f"Wrote {json_path}")
    print(f"Wrote {csv_path}")
    print(f"Wrote {map_path}")
    print(f"Done in {elapsed:.1f}s")


if __name__ == "__main__":
    main()
