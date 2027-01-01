#!/usr/bin/env python3
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
INPUT_JSON = DATA_DIR / "verified_rentals.json"
META_JSON = DATA_DIR / "metadata_1bhk.json"
RECS_JSON = DATA_DIR / "recommended_1bhk.json"
LOCS_JSON = DATA_DIR / "locations_1bhk.json"
OUTPUT_HTML = ROOT / "verified_rentals.html"
SNAPSHOT_DATE = date(2026, 12, 31)

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

EXCLUDED_IDS = {
    "nb-8a9fbb8288665dc60188668585191881",
    "nb-8aa9af75a2a62bfc01a2a65f0f280d1a",
}


def parse_posted_date(raw: str | None) -> tuple[str | None, str | None, str]:
    s = (raw or "").strip()
    if not s:
        return None, None, "Date unclear"

    low = s.lower()
    if low == "today":
        iso = SNAPSHOT_DATE.isoformat()
        return iso, iso[:7], s
    if low == "yesterday":
        d = date(SNAPSHOT_DATE.year, SNAPSHOT_DATE.month, SNAPSHOT_DATE.day - 1)
        iso = d.isoformat()
        return iso, iso[:7], s

    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if m:
        iso = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        return iso, iso[:7], s

    m = re.match(r"^([A-Za-z]{3,})\s+(\d{1,2}),?\s*(\d{4})$", s)
    if m and m.group(1)[:3].lower() in MONTHS:
        mo = MONTHS[m.group(1)[:3].lower()]
        dy = int(m.group(2))
        yr = int(m.group(3))
        try:
            iso = date(yr, mo, dy).isoformat()
            return iso, iso[:7], s
        except ValueError:
            pass

    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,}),?\s*(\d{2,4})?", s)
    if m and m.group(2)[:3].lower() in MONTHS:
        mo = MONTHS[m.group(2)[:3].lower()]
        dy = int(m.group(1))
        yr_raw = m.group(3)
        if yr_raw and len(yr_raw) == 4:
            yr = int(yr_raw)
        else:
            yr = SNAPSHOT_DATE.year
        try:
            iso = date(yr, mo, dy).isoformat()
            return iso, iso[:7], s
        except ValueError:
            pass

    m = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b", low)
    if m:
        mo = MONTHS[m.group(1)]
        yr = SNAPSHOT_DATE.year if mo <= SNAPSHOT_DATE.month else SNAPSHOT_DATE.year - 1
        return None, f"{yr:04d}-{mo:02d}", s

    return None, None, s


def norm_furnishing(raw: str | None) -> str:
    s = (raw or "").strip().lower()
    if "semi" in s:
        return "Semi-furnished"
    if "unfurn" in s or "un furn" in s:
        return "Unfurnished"
    if "full" in s or s == "furnished":
        return "Furnished"
    return "Check ad"


def clean_title(title: str | None) -> str:
    t = re.sub(r"\s+", " ", (title or "")).strip()
    t = re.sub(r"\s*,\s*India$", "", t, flags=re.I)
    return t or "1BHK House for Rent"


def parse_available(raw: str | None) -> tuple[str, str | None, str]:
    s = (raw or "").strip()
    if not s or s.lower() in ("check ad", "not stated", "n/a"):
        return "unknown", None, "Check ad"
    low = s.lower()
    if any(k in low for k in ("immediately", "immediate", "available now", "ready to move")):
        return "immediate", SNAPSHOT_DATE.isoformat(), "Ready now"
    iso, ym, _ = parse_posted_date(s)
    if iso:
        d = date.fromisoformat(iso)
        if d <= SNAPSHOT_DATE:
            return "immediate", iso, "Ready now"
        return "future", iso, d.strftime("%b %d")
    if ym:
        yr, mo = (int(v) for v in ym.split("-"))
        if (yr, mo) <= (SNAPSHOT_DATE.year, SNAPSHOT_DATE.month):
            return "immediate", None, "Ready now"
        return "future", None, s
    return "unknown", None, "Check ad"


def main() -> None:
    raw = json.loads(INPUT_JSON.read_text(encoding="utf-8"))
    meta_by_id = json.loads(META_JSON.read_text(encoding="utf-8")) if META_JSON.exists() else {}
    recs_data = json.loads(RECS_JSON.read_text(encoding="utf-8")) if RECS_JSON.exists() else {}
    recs_list = recs_data.get("recommendations", [])
    recs_by_id = {r["id"]: r for r in recs_list}
    locs_by_id = (
        {r["id"]: r for r in json.loads(LOCS_JSON.read_text(encoding="utf-8"))}
        if LOCS_JSON.exists()
        else {}
    )

    items: list[dict] = []
    for x in raw:
        if x.get("bhk") != "1BHK" or x.get("shared"):
            continue
        if x.get("id") in EXCLUDED_IDS:
            continue

        iso, ym, raw_date = parse_posted_date(x.get("posted_on"))
        is_dec = (ym == "2026-12")
        imgs = [u for u in (x.get("images") or []) if isinstance(u, str) and u.startswith("https://")]
        cover = x.get("cover_image") if isinstance(x.get("cover_image"), str) and x.get("cover_image").startswith("https://") else (imgs[0] if imgs else None)
        if cover and cover not in imgs:
            imgs.insert(0, cover)

        rec = recs_by_id.get(x["id"])
        meta = meta_by_id.get(x["id"], {})
        loc = locs_by_id.get(x["id"], {})
        sv_img_raw = loc.get("streetview_image")
        sv_img = sv_img_raw.replace("\\", "/") if sv_img_raw and (ROOT / sv_img_raw).exists() else None
        live_active = meta.get("live_active")
        posted_source = meta.get("live_posted_on") or x.get("posted_on")
        iso, ym, raw_date = parse_posted_date(posted_source)
        if meta.get("live_posted_iso"):
            iso = meta["live_posted_iso"]
            ym = iso[:7]
        is_dec = (ym == "2026-12")
        avail_source = meta.get("live_available") or x.get("available")
        avail_status, avail_iso, avail_label = parse_available(avail_source)
        avail_raw = (avail_source or "Check ad").strip() or "Check ad"
        role = meta.get("listed_by_role") or "unknown"
        items.append({
            "id": x["id"],
            "source": x.get("source") or "Listing",
            "scope": x.get("scope") or "extended",
            "dist_km": x.get("dist_km"),
            "locality": x.get("locality") or "Chennai",
            "sub_locality": x.get("sub_locality") or "",
            "status": x.get("status") or "lead_confirm_deposit",
            "title": clean_title(x.get("title")),
            "rent": int(x.get("rent") or 0),
            "maintenance": int(x.get("maintenance") or 0),
            "total_rent": int(x.get("total_rent") or x.get("rent") or 0),
            "deposit": int(x.get("deposit") or 0),
            "furnishing": norm_furnishing(x.get("furnishing")),
            "tenant": (x.get("tenant") or "Not listed").strip() or "Not listed",
            "sqft": (x.get("sqft") or "").strip(),
            "avail_status": avail_status,
            "avail_iso": avail_iso,
            "avail_label": avail_label,
            "avail_raw": avail_raw,
            "posted_iso": iso,
            "posted_month": ym,
            "posted_raw": raw_date,
            "is_dec": is_dec,
            "live_active": live_active,
            "role": role,
            "pub_name": meta.get("public_contact_name"),
            "pub_phone": meta.get("public_contact_phone"),
            "contact_gate": meta.get("contact_gate"),
            "floor_label": meta.get("floor_label"),
            "bathrooms": meta.get("bathrooms"),
            "balconies": meta.get("balconies"),
            "parking": meta.get("parking"),
            "facing": meta.get("facing"),
            "age": meta.get("property_age"),
            "water": meta.get("water_supply"),
            "btype": meta.get("building_type"),
            "street": meta.get("street") or loc.get("street"),
            "address": loc.get("address"),
            "lat": loc.get("lat"),
            "lng": loc.get("lng"),
            "loc_precision": loc.get("precision"),
            "street_view_url": loc.get("street_view_url"),
            "google_maps_url": loc.get("google_maps_url"),
            "sv_img": sv_img,
            "sv_date": loc.get("streetview_date"),
            "amenities": meta.get("amenities") or [],
            "desc": meta.get("description"),
            "url": x.get("url") or "#",
            "cover_image": cover,
            "images": imgs,
            "note": (x.get("note") or "").strip(),
            "rec_rank": rec["rank"] if rec else None,
            "rec_tier": rec["tier"] if rec else None,
            "rec_score": rec.get("checklist_score", rec.get("meta_score")) if rec else None,
            "rec_obs": rec["image_observations"] if rec else None,
            "rec_checklist": rec.get("checklist") if rec else None,
            "rec_sv_obs": rec.get("streetview_observation") if rec else None,
            "rec_strengths": rec["strengths"] if rec else None,
            "rec_caveats": rec["caveats"] if rec else None,
        })

    items.sort(key=lambda r: (
        r["rec_rank"] is None,
        r["rec_rank"] or 999,
        not r["is_dec"],
        r["posted_iso"] or "",
    ))

    total_count = len(items)
    live_dead_count = sum(1 for r in items if r["live_active"] is False)
    owner_count = sum(1 for r in items if r["role"] == "owner")
    dec_count = sum(1 for r in items if r["is_dec"])
    imm_count = sum(1 for r in items if r["avail_status"] == "immediate")
    dec_imm_count = sum(1 for r in items if r["is_dec"] and r["avail_status"] == "immediate")
    dec_photo_count = sum(1 for r in items if r["is_dec"] and r["cover_image"])
    target_count = sum(1 for r in items if r["scope"] == "target")
    nearby_count = sum(1 for r in items if r["scope"] == "nearby")
    extended_count = sum(1 for r in items if r["scope"] == "extended")

    source_counts: dict[str, int] = {}
    for r in items:
        source_counts[r["source"]] = source_counts.get(r["source"], 0) + 1
    source_options = sorted(source_counts.items(), key=lambda kv: (-kv[1], kv[0]))

    localities = sorted({r["locality"] for r in items if r["scope"] == "target"})
    data_json = json.dumps(items, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    source_opt_html = "\n".join(
        f'<option value="{src}">{src} ({cnt})</option>' for src, cnt in source_options
    )
    loc_chip_html = "\n".join(
        f'<button type="button" class="chip" data-loc="{loc}" aria-pressed="false">{loc}</button>'
        for loc in localities
    )

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Veedu - Chennai 1BHK houses ({total_count} listings)</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='7' fill='%23a94a16'/><path d='M8 16 16 9l8 7v8a1 1 0 0 1-1 1h-5v-6h-4v6H9a1 1 0 0 1-1-1z' fill='%23f4efe3'/></svg>">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Instrument+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@500&display=swap" rel="stylesheet">
<style>
:root {{
  --bg: #f4efe3;
  --surface: #fbf8f1;
  --surface-alt: #ece5d6;
  --ink: #26221c;
  --muted: #5c5448;
  --line: #d8ceba;
  --accent: #a94a16;
  --accent-hover: #8e3d11;
  --accent-soft: #f5e6dc;
  --accent-ink: #ffffff;
  --ok-bg: #e6f0e4;
  --ok-ink: #214d1f;
  --warn-bg: #f7ecd8;
  --warn-ink: #734608;
  --scrim: rgba(21, 18, 14, 0.78);
  --font-display: "Fraunces", "Iowan Old Style", Georgia, serif;
  --font-sans: "Instrument Sans", "Segoe UI", system-ui, sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, monospace;
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg: #15120e;
    --surface: #1f1b15;
    --surface-alt: #2a241c;
    --ink: #f1e9db;
    --muted: #b5aa98;
    --line: #3a3228;
    --accent: #e07b42;
    --accent-hover: #ea925f;
    --accent-soft: #342218;
    --accent-ink: #15120e;
    --ok-bg: #1c311b;
    --ok-ink: #9bd697;
    --warn-bg: #362813;
    --warn-ink: #f0c075;
    --scrim: rgba(21, 18, 14, 0.88);
  }}
}}

*, *::before, *::after {{ box-sizing: border-box; }}
html {{
  background: var(--bg);
  color: var(--ink);
  font-family: var(--font-sans);
  -webkit-tap-highlight-color: transparent;
}}
body {{
  margin: 0;
  min-height: 100dvh;
  background: var(--bg);
  color: var(--ink);
  font-size: 0.875rem;
  line-height: 1.45;
  overflow-x: hidden;
}}
a {{ color: inherit; }}
button, a, [role="button"] {{ touch-action: manipulation; }}
button, [role="button"] {{
  font-family: inherit;
  user-select: none;
  -webkit-user-select: none;
  -webkit-touch-callout: none;
}}

.wrap {{
  max-width: 1320px;
  margin: 0 auto;
  padding: 0 16px;
}}
@media (min-width: 768px) {{
  .wrap {{ padding: 0 24px; }}
}}

.site-header {{
  padding: 20px 0 14px;
  border-bottom: 1px solid var(--line);
}}
.header-inner {{
  display: flex;
  flex-direction: column;
  gap: 8px;
}}
@media (min-width: 768px) {{
  .header-inner {{
    flex-direction: row;
    align-items: flex-end;
    justify-content: space-between;
    gap: 24px;
  }}
}}
h1 {{
  margin: 0;
  font-family: var(--font-display);
  font-size: clamp(1.65rem, 2.6vw, 2.15rem);
  font-weight: 600;
  line-height: 1.12;
  letter-spacing: -0.02em;
}}
.summary {{
  margin: 6px 0 0;
  color: var(--muted);
  max-width: 70ch;
}}
.nav-link {{
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  font-weight: 600;
  color: var(--accent);
  text-decoration: none;
  white-space: nowrap;
  flex-shrink: 0;
  transition: color 160ms var(--ease-out);
}}

.recs-section {{
  padding: 20px 0 22px;
  border-bottom: 1px solid var(--line);
  background: var(--surface-alt);
}}
.section-head {{
  margin-bottom: 14px;
  max-width: 72ch;
}}
.section-head h2 {{
  margin: 0;
  font-family: var(--font-display);
  font-size: 1.2rem;
  font-weight: 600;
  line-height: 1.25;
  letter-spacing: -0.01em;
}}
.section-head p {{
  margin: 4px 0 0;
  color: var(--muted);
}}
.recs-grid {{
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: minmax(276px, 84vw);
  gap: 14px;
  overflow-x: auto;
  scroll-snap-type: x mandatory;
  padding-bottom: 6px;
  scrollbar-width: thin;
}}
@media (min-width: 768px) {{
  .recs-grid {{
    grid-auto-flow: row;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    overflow-x: visible;
    padding-bottom: 0;
  }}
  .rec-card.lead {{
    grid-column: 1 / -1;
    display: grid;
    grid-template-columns: minmax(280px, 42%) minmax(0, 1fr);
  }}
  .rec-card.lead .photo-box {{
    aspect-ratio: auto;
    min-height: 240px;
    height: 100%;
  }}
}}
@media (min-width: 1120px) {{
  .recs-grid {{
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }}
  .rec-card.lead {{
    grid-column: span 2;
    grid-template-columns: minmax(240px, 48%) minmax(0, 1fr);
  }}
}}
.rec-card {{
  scroll-snap-align: start;
  display: flex;
  flex-direction: column;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 10px;
  overflow: hidden;
  transition: border-color 160ms var(--ease-out);
}}
.rec-body {{
  padding: 12px 14px 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex: 1;
}}
.rec-tier {{
  font-family: var(--font-mono);
  font-size: 0.72rem;
  font-weight: 500;
  color: var(--accent);
}}
.rec-note {{
  margin: 0;
  font-size: 0.8125rem;
  color: var(--muted);
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}}
.rec-card.lead .rec-note {{
  -webkit-line-clamp: 5;
}}
.rec-actions {{
  margin-top: auto;
  padding-top: 8px;
  border-top: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}}
.btn-secondary {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 36px;
  padding: 6px 10px;
  border-radius: 6px;
  border: 1px solid var(--line);
  background: var(--surface-alt);
  color: var(--ink);
  font-size: 0.8125rem;
  font-weight: 600;
  text-decoration: none;
  cursor: pointer;
  position: relative;
  transition: transform 150ms var(--ease-out), border-color 160ms var(--ease-out), background-color 160ms var(--ease-out);
}}
.btn-secondary::after {{
  content: "";
  position: absolute;
  inset: -4px;
}}
.btn-link {{
  display: inline-flex;
  align-items: center;
  min-height: 36px;
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--accent);
  text-decoration: none;
  transition: color 160ms var(--ease-out);
}}

.filters {{
  position: sticky;
  top: 0;
  z-index: 20;
  background: var(--bg);
  border-bottom: 1px solid var(--line);
  padding: 10px 0;
}}
.filter-row {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}}
.filter-row + .filter-row {{
  margin-top: 8px;
}}
.chip-rail {{
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: nowrap;
  overflow-x: auto;
  scrollbar-width: none;
  max-width: 100%;
  padding-bottom: 2px;
}}
.chip-rail::-webkit-scrollbar {{ display: none; }}
@media (min-width: 1024px) {{
  .chip-rail {{ flex-wrap: wrap; overflow-x: visible; }}
}}
.chip {{
  display: inline-flex;
  align-items: center;
  min-height: 36px;
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--ink);
  font-size: 0.8125rem;
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
  position: relative;
  transition: transform 150ms var(--ease-out), color 160ms var(--ease-out), background-color 160ms var(--ease-out), border-color 160ms var(--ease-out);
}}
.chip::after {{
  content: "";
  position: absolute;
  inset: -4px 0;
}}
.chip.active {{
  background: var(--accent-soft);
  border-color: var(--accent);
  color: var(--accent);
  font-weight: 600;
}}
.chip.primary-toggle.active {{
  background: var(--accent);
  border-color: var(--accent);
  color: var(--accent-ink);
}}
.rail-sep {{
  width: 1px;
  height: 20px;
  background: var(--line);
  flex-shrink: 0;
  margin: 0 2px;
}}
.result-count {{
  margin-left: auto;
  font-family: var(--font-mono);
  font-size: 0.75rem;
  font-weight: 500;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}}
.controls-grid {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  width: 100%;
}}
@media (min-width: 768px) {{
  .controls-grid {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
  }}
}}
select, input[type="search"] {{
  min-height: 44px;
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--ink);
  font-family: inherit;
  font-size: 1rem;
}}
@media (min-width: 768px) {{
  select, input[type="search"] {{
    min-height: 36px;
    font-size: 0.875rem;
  }}
  input[type="search"] {{
    min-width: 210px;
    flex: 1 1 210px;
    max-width: 280px;
  }}
}}
.check-pill {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 36px;
  padding: 0 8px;
  font-size: 0.8125rem;
  font-weight: 500;
  color: var(--ink);
  cursor: pointer;
  white-space: nowrap;
}}
.check-pill input {{
  accent-color: var(--accent);
  width: 16px;
  height: 16px;
  margin: 0;
}}
.reset-btn {{
  min-height: 36px;
  padding: 6px 10px;
  border: none;
  background: transparent;
  color: var(--accent);
  font-size: 0.8125rem;
  font-weight: 600;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 2px;
  transition: transform 150ms var(--ease-out), color 160ms var(--ease-out);
}}
.reset-btn[hidden] {{ display: none; }}

main {{
  padding: 20px 0 36px;
}}
#grid {{
  display: grid;
  grid-template-columns: 1fr;
  gap: 16px;
}}
@media (min-width: 640px) {{
  #grid {{ grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); }}
}}
.card {{
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 10px;
  overflow: hidden;
  transition: border-color 160ms var(--ease-out);
}}
.photo-box {{
  position: relative;
  aspect-ratio: 16 / 10;
  background: var(--surface-alt);
  overflow: hidden;
  cursor: pointer;
}}
.photo-box img {{
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}}
.no-photo {{
  width: 100%;
  height: 100%;
  display: grid;
  place-items: center;
  color: var(--muted);
  font-size: 0.8125rem;
  cursor: default;
}}
.badge-tl, .badge-tr, .badge-br {{
  position: absolute;
  font-size: 0.72rem;
  font-weight: 600;
  line-height: 1.2;
  padding: 4px 8px;
  border-radius: 999px;
  pointer-events: none;
}}
.badge-tl {{
  top: 8px;
  left: 8px;
}}
.badge-tr {{
  top: 8px;
  right: 8px;
  background: var(--scrim);
  color: #f1e9db;
  font-family: var(--font-mono);
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}}
.badge-br {{
  bottom: 8px;
  right: 8px;
  background: var(--scrim);
  color: #f1e9db;
  font-family: var(--font-mono);
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}}
.pill-ok {{ background: var(--ok-bg); color: var(--ok-ink); }}
.pill-warn {{ background: var(--warn-bg); color: var(--warn-ink); }}
.pill-rec {{ background: var(--accent); color: var(--accent-ink); }}
.thumb-strip {{
  display: flex;
  gap: 4px;
  padding: 6px 10px 0;
  overflow-x: auto;
  scrollbar-width: none;
}}
.thumb-strip::-webkit-scrollbar {{ display: none; }}
.thumb-strip button {{
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 0;
  background: var(--surface-alt);
  width: 48px;
  height: 32px;
  flex-shrink: 0;
  overflow: hidden;
  cursor: pointer;
}}
.thumb-strip img {{
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}}
.card-body {{
  padding: 12px 14px 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex: 1;
}}
.price-row {{
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}}
.rent-figure {{
  font-family: var(--font-display);
  font-size: 1.25rem;
  font-weight: 700;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}}
.maint-text {{
  font-size: 0.75rem;
  color: var(--muted);
  margin-left: 6px;
}}
.type-tag {{
  font-family: var(--font-mono);
  font-size: 0.72rem;
  font-weight: 500;
  color: var(--muted);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 2px 6px;
  flex-shrink: 0;
}}
.card h3, .rec-card h3 {{
  margin: 0;
  font-size: 0.95rem;
  font-weight: 600;
  line-height: 1.3;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}}
.facts {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px 10px;
  margin: 2px 0 0;
}}
.fact {{
  display: flex;
  flex-direction: column;
  gap: 1px;
}}
.fact dt {{
  font-size: 0.7rem;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}}
.fact dd {{
  margin: 0;
  font-size: 0.8125rem;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}}
.meta-strip {{
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.amenity-row {{
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}}
.amenity-pill {{
  font-family: var(--font-mono);
  font-size: 0.72rem;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--surface-alt);
  border: 1px solid var(--line);
  color: var(--ink);
}}
.dlg-desc {{
  margin: 0;
  font-size: 0.8125rem;
  color: var(--muted);
  max-height: 9rem;
  overflow-y: auto;
  padding: 8px 10px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: var(--bg);
}}
.warn-note {{
  background: var(--warn-bg);
  color: var(--warn-ink);
  font-size: 0.75rem;
  padding: 6px 8px;
  border-radius: 6px;
}}
.card-footer {{
  margin-top: auto;
  padding-top: 10px;
  border-top: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 0.8125rem;
}}
.loc-meta {{
  font-family: var(--font-mono);
  font-size: 0.75rem;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}}
.card-footer a {{
  color: var(--accent);
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
  flex-shrink: 0;
  transition: color 160ms var(--ease-out);
}}
.card-footer .footer-links {{
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}}
.card-footer .sv-link {{
  color: var(--muted);
  font-weight: 500;
}}
.dlg-sv {{
  border: 1px solid var(--line);
  border-radius: 8px;
  overflow: hidden;
  background: var(--surface-alt);
}}
.dlg-sv img {{
  display: block;
  width: 100%;
  max-height: 260px;
  object-fit: cover;
}}
.dlg-sv-cap {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 10px;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--muted);
}}
.dlg-sv-cap a {{
  color: var(--accent);
  font-weight: 600;
  text-decoration: none;
}}

.more-wrap {{
  display: flex;
  justify-content: center;
  margin-top: 24px;
}}
.more-btn {{
  min-height: 44px;
  padding: 10px 20px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--ink);
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: transform 150ms var(--ease-out), border-color 160ms var(--ease-out);
}}
.empty-state {{
  grid-column: 1 / -1;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 32px 20px;
  text-align: left;
  max-width: 560px;
}}
.empty-state h3 {{
  margin: 0 0 6px;
  font-family: var(--font-display);
  font-size: 1.15rem;
}}
.empty-state p {{
  margin: 0 0 14px;
  color: var(--muted);
}}

.site-footer {{
  border-top: 1px solid var(--line);
  padding: 24px 0 40px;
}}
.caveats-head {{
  margin: 0 0 10px;
  font-family: var(--font-display);
  font-size: 1.05rem;
  font-weight: 600;
}}
.caveats-list {{
  margin: 0 0 16px;
  padding-left: 18px;
  max-width: 72ch;
  color: var(--muted);
  display: grid;
  gap: 6px;
}}
@media (min-width: 768px) {{
  .caveats-list {{
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px 28px;
    max-width: 960px;
  }}
}}
.footer-line {{
  margin: 0;
  font-size: 0.8125rem;
  color: var(--muted);
}}

dialog#viewer {{
  width: min(96vw, 1040px);
  max-height: 92dvh;
  padding: 0;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
  color: var(--ink);
  overscroll-behavior: contain;
}}
dialog#viewer::backdrop {{
  background: rgba(21, 18, 14, 0.82);
}}
dialog#viewer[open] {{
  animation: dialog-in 200ms var(--ease-out);
}}
@keyframes dialog-in {{
  from {{ opacity: 0; transform: scale(0.96); }}
  to {{ opacity: 1; transform: scale(1); }}
}}
.dlg-head {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--line);
}}
.dlg-head h2 {{
  margin: 0;
  font-size: 0.95rem;
  font-weight: 600;
  line-height: 1.3;
}}
.dlg-stage {{
  background: var(--surface-alt);
  display: grid;
  place-items: center;
  min-height: 220px;
  max-height: 60dvh;
  overflow: hidden;
  padding: 8px;
}}
.dlg-stage img {{
  max-width: 100%;
  max-height: 58dvh;
  object-fit: contain;
  display: block;
}}
.dlg-fallback {{
  color: var(--muted);
  text-align: center;
  padding: 24px;
  max-width: 44ch;
}}
.dlg-nav {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  border-bottom: 1px solid var(--line);
  font-family: var(--font-mono);
  font-size: 0.78rem;
  color: var(--muted);
}}
.dlg-details {{
  padding: 14px 16px 16px;
  display: grid;
  gap: 12px;
}}
.dlg-facts {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 8px 12px;
  margin: 0;
}}
.dlg-obs {{
  margin: 0;
  padding: 8px 10px;
  background: var(--surface-alt);
  border-radius: 6px;
  font-size: 0.8125rem;
  color: var(--ink);
  white-space: pre-line;
}}
.dlg-foot {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
}}
.btn-primary {{
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  padding: 0 16px;
  border-radius: 8px;
  background: var(--accent);
  color: var(--accent-ink);
  font-weight: 600;
  text-decoration: none;
  transition: transform 150ms var(--ease-out), background-color 160ms var(--ease-out);
}}

button:active,
.chip:active,
.btn-secondary:active,
.btn-primary:active,
.more-btn:active {{
  transform: scale(0.97);
}}
@media (hover: hover) and (pointer: fine) {{
  .card:hover, .rec-card:hover {{ border-color: var(--accent); }}
  .chip:hover:not(.active) {{ border-color: var(--muted); }}
  .more-btn:hover, .btn-secondary:hover {{ border-color: var(--accent); }}
  .btn-primary:hover {{ background: var(--accent-hover); }}
  .nav-link:hover, .card-footer a:hover, .btn-link:hover {{
    color: var(--accent-hover);
    text-decoration: underline;
  }}
}}
@media (prefers-reduced-motion: reduce) {{
  html {{ scroll-behavior: auto !important; }}
  *, *::before, *::after {{
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-property: color, background-color, border-color, opacity, fill, stroke !important;
    transition-duration: 150ms !important;
  }}
}}
</style>
</head>
<body>
<header class="site-header">
  <div class="wrap header-inner">
    <div>
      <h1>Chennai 1BHK houses</h1>
      <p class="summary">{total_count} non-shared 1BHKs from six sites ({owner_count} owner-listed, {live_dead_count} rented out). {dec_imm_count} posted in Dec 2026 with immediate key possession. Updated Dec 31, 2026.</p>
    </div>
    <a class="nav-link" href="chennai_rent_map.html">Open full OLX map</a>
  </div>
</header>

<section class="recs-section" aria-labelledby="recs-heading">
  <div class="wrap">
    <div class="section-head">
      <h2 id="recs-heading">Shortlisted picks</h2>
      <p>Top non-shared 1BHK listings chosen from December 2026 posts after reading the data and inspecting every cover photo. Trade-offs are listed on each card.</p>
    </div>
    <div class="recs-grid" id="recs-grid"></div>
  </div>
</section>

<nav class="filters" aria-label="Filter 1BHK listings">
  <div class="wrap">
    <div class="filter-row">
      <div class="chip-rail">
        <button type="button" class="chip primary-toggle active" id="dec-toggle" aria-pressed="true">December 2026 only ({dec_count})</button>
        <button type="button" class="chip primary-toggle active" id="imm-toggle" aria-pressed="true">Immediate possession ({imm_count})</button>
        <span class="rail-sep" aria-hidden="true"></span>
        <button type="button" class="chip active" data-scope="all" aria-pressed="true">All areas</button>
        <button type="button" class="chip" data-scope="target" aria-pressed="false">Target ({target_count})</button>
        <button type="button" class="chip" data-scope="nearby" aria-pressed="false">Nearby ({nearby_count})</button>
        <button type="button" class="chip" data-scope="extended" aria-pressed="false">Extended ({extended_count})</button>
        <span class="rail-sep" aria-hidden="true"></span>
        <button type="button" class="chip active" data-loc="all" aria-pressed="true">All localities</button>
        {loc_chip_html}
      </div>
      <span class="result-count" id="result-count" aria-live="polite">Showing {dec_imm_count} of {total_count} 1BHKs</span>
    </div>
    <div class="filter-row">
      <div class="controls-grid">
        <select id="source-sel" aria-label="Source site">
          <option value="all">All sources</option>
          {source_opt_html}
        </select>
        <select id="status-sel" aria-label="Deposit status">
          <option value="all">All deposits</option>
          <option value="verified_active">Verified under Rs 50k</option>
          <option value="lead_confirm_deposit">Confirm deposit on ad</option>
        </select>
        <select id="rent-sel" aria-label="Max total rent">
          <option value="15000">Up to Rs 15k</option>
          <option value="12000">Up to Rs 12k</option>
          <option value="10000">Up to Rs 10k</option>
          <option value="8000">Up to Rs 8k</option>
          <option value="999999">Any rent</option>
        </select>
        <select id="furn-sel" aria-label="Furnishing">
          <option value="all">Any furnishing</option>
          <option value="Unfurnished">Unfurnished</option>
          <option value="Semi-furnished">Semi-furnished</option>
          <option value="Furnished">Furnished</option>
          <option value="Check ad">Check ad</option>
        </select>
        <select id="sort-sel" aria-label="Sort listings">
          <option value="newest_photos">Newest + photos</option>
          <option value="rent_asc">Lowest total rent</option>
          <option value="photos_desc">Most photos</option>
          <option value="dist_asc">Closest to target</option>
          <option value="newest">Newest posted</option>
        </select>
        <input type="search" id="search-input" placeholder="Search area or title" aria-label="Search by area, street, or title">
        <label class="check-pill"><input type="checkbox" id="photos-only"> With photos</label>
        <label class="check-pill"><input type="checkbox" id="owner-only"> Owner only</label>
        <button type="button" class="reset-btn" id="reset-btn" hidden>Reset filters</button>
      </div>
    </div>
  </div>
</nav>

<main class="wrap">
  <div id="grid"></div>
  <div class="more-wrap">
    <button type="button" class="more-btn" id="more-btn" hidden></button>
  </div>
</main>

<footer class="site-footer">
  <div class="wrap">
    <h2 class="caveats-head">Before you call</h2>
    <ul class="caveats-list">
      <li>Sharing rooms, PGs, 1RKs, 2BHKs, and 3BHK+ ads are removed from this view.</li>
      <li>Rent and deposit numbers come directly from the source sites; call the owner to confirm availability and final terms.</li>
      <li>Map pins are exact for most NoBroker, Magicbricks, and 99acres ads; OLX, Housing.com, and FindGhosla pins mark area centres.</li>
      <li>Some ads list unusually low rents or Rs 1 deposits as placeholders; check the original post before visiting.</li>
    </ul>
    <p class="footer-line">Veedu snapshot built Dec 31, 2026 from NoBroker, OLX, Housing.com, Magicbricks, 99acres, and FindGhosla. Not a broker or listing platform.</p>
  </div>
</footer>

<dialog id="viewer" aria-label="Listing photos and details">
  <div class="dlg-head">
    <h2 id="dlg-title">Listing photos</h2>
    <button type="button" class="btn-secondary" id="dlg-close">Close</button>
  </div>
  <div class="dlg-stage" id="dlg-stage"></div>
  <div class="dlg-nav">
    <button type="button" class="btn-secondary" id="dlg-prev">Previous</button>
    <span id="dlg-counter">Photo 0 of 0</span>
    <button type="button" class="btn-secondary" id="dlg-next">Next</button>
  </div>
  <div class="dlg-details">
    <dl class="dlg-facts" id="dlg-facts"></dl>
    <div class="amenity-row" id="dlg-amenities" hidden></div>
    <p class="dlg-desc" id="dlg-desc" hidden></p>
    <p class="dlg-obs" id="dlg-obs" hidden></p>
    <figure class="dlg-sv" id="dlg-sv" style="margin:0" hidden>
      <img id="dlg-sv-img" src="" alt="Google Street View" loading="lazy">
      <figcaption class="dlg-sv-cap">
        <span id="dlg-sv-label">Google Street View</span>
        <a id="dlg-sv-open" href="#" target="_blank" rel="noopener noreferrer">Open interactive view</a>
      </figcaption>
    </figure>
    <div class="dlg-foot">
      <a class="btn-secondary" id="dlg-maps" href="#" target="_blank" rel="noopener noreferrer" hidden>Google Maps</a>
      <a class="btn-secondary" id="dlg-streetview" href="#" target="_blank" rel="noopener noreferrer" hidden>Street View</a>
      <a class="btn-primary" id="dlg-link" href="#" target="_blank" rel="noopener noreferrer">Open original ad</a>
    </div>
  </div>
</dialog>

<script>
const SNAPSHOT = "{SNAPSHOT_DATE.isoformat()}";
const DATA = {data_json};
const BATCH = 24;

const state = {{
  decOnly: true,
  immOnly: true,
  scope: "all",
  loc: "all",
  source: "all",
  status: "all",
  maxRent: 15000,
  furn: "all",
  sort: "newest_photos",
  q: "",
  photosOnly: false,
  ownerOnly: false,
  limit: BATCH
}};

const MONTHS_SHORT = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const snapMs = Date.parse(SNAPSHOT + "T00:00:00Z");

function esc(s) {{
  return String(s ?? "").replace(/[&<>"']/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));
}}

function fmtMoney(n) {{
  return "Rs " + Number(n || 0).toLocaleString("en-IN");
}}

function fmtDate(iso) {{
  if (!iso) return "";
  const [y, m, d] = iso.split("-").map(Number);
  return MONTHS_SHORT[m - 1] + " " + d + ", " + y;
}}

function relDate(item) {{
  if (item.posted_iso) {{
    const itemMs = Date.parse(item.posted_iso + "T00:00:00Z");
    const days = Math.max(0, Math.round((snapMs - itemMs) / 86400000));
    let label;
    if (days === 0) label = "Today";
    else if (days === 1) label = "1d ago";
    else if (days < 7) label = days + "d ago";
    else if (days < 30) label = Math.floor(days / 7) + "w ago";
    else if (days < 365) label = Math.floor(days / 30) + "mo ago";
    else label = Math.floor(days / 365) + "y ago";
    return {{ label, tip: "Posted " + fmtDate(item.posted_iso), sortVal: days }};
  }}
  if (item.posted_month === "2026-12") {{
    return {{ label: "Dec 2026", tip: "Posted Dec 2026 (day not listed)", sortVal: 18 }};
  }}
  if (item.posted_month) {{
    const [y, m] = item.posted_month.split("-").map(Number);
    const ml = MONTHS_SHORT[m - 1] + " " + y;
    return {{ label: ml, tip: "Posted " + ml + " (day not listed)", sortVal: 45 }};
  }}
  return {{ label: "Date unclear", tip: "Original date text: " + (item.posted_raw || "missing"), sortVal: 999 }};
}}

function fmtDeposit(d) {{
  return d > 100 ? fmtMoney(d) : "Confirm";
}}

function fmtMaint(m) {{
  return m > 0 ? "+Rs " + Number(m).toLocaleString("en-IN") + " maint." : "Maint. incl.";
}}

function fmtDist(d) {{
  if (d === null || d === undefined || d === "") return "";
  return Number(d).toFixed(1) + " km";
}}

function fmtMetaStrip(item) {{
  const parts = [];
  if (item.floor_label) parts.push(item.floor_label);
  if (item.parking && String(item.parking).toLowerCase() !== "none") parts.push(item.parking + " park");
  if (item.water) parts.push(item.water);
  return parts.join(" - ");
}}

function fmtRole(item) {{
  const r = item.role || "unknown";
  if (r === "owner") return "Owner";
  if (r === "broker") return "Broker";
  if (r === "agent") return "Agent";
  return "Unknown";
}}

function fmtPinPrecision(p) {{
  if (p === "exact_listing") return "Exact pin";
  if (p === "street_geocode") return "Street geocode";
  if (p === "locality_centroid") return "Area centre";
  return "Check ad";
}}

function svTitle(item) {{
  if (item.lat === null || item.lat === undefined || item.lng === null || item.lng === undefined) return "Open Street View";
  return fmtPinPrecision(item.loc_precision) + " (" + Number(item.lat).toFixed(5) + ", " + Number(item.lng).toFixed(5) + ")";
}}

function renderRecs() {{
  const grid = document.getElementById("recs-grid");
  const picks = DATA.filter(x => x.rec_rank !== null).sort((a, b) => a.rec_rank - b.rec_rank);
  grid.innerHTML = picks.map((item, idx) => {{
    const rd = relDate(item);
    const dist = fmtDist(item.dist_km);
    const locLine = dist ? item.locality + " - " + dist : item.locality;
    const isLead = idx === 0;
    const noteText = isLead
      ? item.rec_obs
      : (item.rec_strengths ? item.rec_strengths[0] : "") + (item.rec_caveats && item.rec_caveats[0] ? ". Note: " + item.rec_caveats[0] + "." : "");
    return `<article class="rec-card${{isLead ? " lead" : ""}}">
      <div class="photo-box" data-open="${{esc(item.id)}}" data-idx="0">
        ${{item.cover_image ? `<img src="${{esc(item.cover_image)}}" alt="${{esc(item.title)}}" loading="${{isLead ? "eager" : "lazy"}}" decoding="async"${{isLead ? ' fetchpriority="high"' : ""}}>` : `<div class="no-photo">No photo on ad</div>`}}
        <span class="badge-tl pill-rec">Recommended</span>
        <span class="badge-tr" title="${{esc(rd.tip)}}" aria-label="${{esc(rd.tip)}}">${{esc(rd.label)}}</span>
        ${{item.images.length ? `<span class="badge-br">${{item.images.length}} ${{item.images.length === 1 ? "photo" : "photos"}}</span>` : ""}}
      </div>
      <div class="rec-body">
        <span class="rec-tier">${{esc(item.rec_tier)}}${{item.rec_score ? " (" + item.rec_score + "/100)" : ""}}</span>
        <div class="price-row">
          <div><span class="rent-figure">${{fmtMoney(item.total_rent)}}/mo</span><span class="maint-text">${{fmtMaint(item.maintenance)}}</span></div>
          <span class="type-tag">1BHK</span>
        </div>
        <h3>${{esc(item.title)}}</h3>
        <dl class="facts">
          <div class="fact"><dt>Deposit</dt><dd>${{fmtDeposit(item.deposit)}}</dd></div>
          <div class="fact"><dt>Area</dt><dd>${{esc(item.sqft || "Not listed")}}</dd></div>
          <div class="fact"><dt>Furnishing</dt><dd>${{esc(item.furnishing)}}</dd></div>
          <div class="fact"><dt>Possession</dt><dd title="${{esc(item.avail_raw)}}">${{esc(item.avail_label)}}</dd></div>
        </dl>
        ${{fmtMetaStrip(item) ? `<div class="meta-strip">${{esc(fmtMetaStrip(item))}}</div>` : ""}}
        <p class="rec-note">${{esc(noteText)}}</p>
        <div class="rec-actions">
          <span class="loc-meta">${{esc(locLine)}}</span>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;justify-content:flex-end;">
            <button type="button" class="btn-secondary" data-open="${{esc(item.id)}}" data-idx="0">View photos</button>
            ${{item.street_view_url ? `<a class="btn-secondary" href="${{esc(item.street_view_url)}}" target="_blank" rel="noopener noreferrer" title="${{esc(svTitle(item))}}">Street View</a>` : ""}}
            <a class="btn-link" href="${{esc(item.url)}}" target="_blank" rel="noopener noreferrer">Open ad</a>
          </div>
        </div>
      </div>
    </article>`;
  }}).join("");
}}

function isFiltered() {{
  return !state.decOnly || !state.immOnly || state.scope !== "all" || state.loc !== "all" ||
    state.source !== "all" || state.status !== "all" || state.maxRent !== 15000 ||
    state.furn !== "all" || state.sort !== "newest_photos" || state.q.trim() !== "" || state.photosOnly || state.ownerOnly;
}}

function getFiltered() {{
  const q = state.q.trim().toLowerCase();
  const list = DATA.filter(x => {{
    if (state.decOnly && !x.is_dec) return false;
    if (state.immOnly && x.avail_status !== "immediate") return false;
    if (state.scope !== "all" && x.scope !== state.scope) return false;
    if (state.loc !== "all" && x.locality !== state.loc) return false;
    if (state.source !== "all" && x.source !== state.source) return false;
    if (state.status !== "all" && x.status !== state.status) return false;
    if (x.total_rent > state.maxRent) return false;
    if (state.furn !== "all" && x.furnishing !== state.furn) return false;
    if (state.photosOnly && !x.cover_image) return false;
    if (state.ownerOnly && x.role !== "owner") return false;
    if (x.live_active === false) return false;
    if (q) {{
      const blob = (x.title + " " + x.locality + " " + x.sub_locality + " " + x.source + " " + x.note).toLowerCase();
      if (!blob.includes(q)) return false;
    }}
    return true;
  }});

  list.sort((a, b) => {{
    const ra = relDate(a).sortVal;
    const rb = relDate(b).sortVal;
    if (state.sort === "rent_asc") return a.total_rent - b.total_rent || ra - rb;
    if (state.sort === "photos_desc") return b.images.length - a.images.length || ra - rb;
    if (state.sort === "dist_asc") return (a.dist_km ?? 999) - (b.dist_km ?? 999) || ra - rb;
    if (state.sort === "newest") return ra - rb || (b.images.length - a.images.length);
    const pa = a.cover_image ? 0 : 1;
    const pb = b.cover_image ? 0 : 1;
    return pa - pb || ra - rb || a.total_rent - b.total_rent;
  }});
  return list;
}}

function render() {{
  const items = getFiltered();
  const countEl = document.getElementById("result-count");
  countEl.textContent = items.length === 0
    ? "0 matching 1BHKs"
    : "Showing " + Math.min(items.length, state.limit) + " of " + DATA.length + " 1BHKs" + (items.length !== Math.min(items.length, state.limit) ? " (" + items.length + " match)" : "");

  document.getElementById("reset-btn").hidden = !isFiltered();

  const grid = document.getElementById("grid");
  if (items.length === 0) {{
    const body = state.immOnly
      ? "Try turning off Immediate possession, turning off December 2026 only, or raising the rent limit."
      : (state.decOnly
        ? "Try turning off December 2026 only, raising the rent limit, or clearing your search."
        : "Try raising the rent limit, switching to All areas, or clearing your search.");
    grid.innerHTML = `<div class="empty-state">
      <h3>No 1BHKs match these filters.</h3>
      <p>${{body}}</p>
      <button type="button" class="btn-secondary" id="empty-reset">Reset filters</button>
    </div>`;
    document.getElementById("empty-reset").addEventListener("click", resetFilters);
    document.getElementById("more-btn").hidden = true;
    return;
  }}

  const visible = items.slice(0, state.limit);
  grid.innerHTML = visible.map((item, idx) => {{
    const rd = relDate(item);
    const dist = fmtDist(item.dist_km);
    const locLine = dist ? item.locality + " - " + dist : item.locality;
    const pillClass = item.rec_rank !== null ? "pill-rec" : (item.status === "verified_active" ? "pill-ok" : "pill-warn");
    const pillLabel = item.rec_rank !== null ? "Recommended" : (item.status === "verified_active" ? "Deposit verified" : "Confirm deposit");
    const thumbs = item.images.length > 1
      ? `<div class="thumb-strip">${{item.images.slice(0, 5).map((u, ti) =>
          `<button type="button" data-open="${{esc(item.id)}}" data-idx="${{ti}}" aria-label="View photo ${{ti + 1}}"><img src="${{esc(u)}}" alt="" loading="lazy" decoding="async"></button>`
        ).join("")}}</div>`
      : "";
    return `<article class="card">
      <div class="photo-box" data-open="${{esc(item.id)}}" data-idx="0">
        ${{item.cover_image ? `<img src="${{esc(item.cover_image)}}" alt="${{esc(item.title)}}" loading="${{idx < 3 ? "eager" : "lazy"}}" decoding="async"${{idx === 0 ? ' fetchpriority="high"' : ""}}>` : `<div class="no-photo">No photo on ad</div>`}}
        <span class="badge-tl ${{pillClass}}">${{pillLabel}}</span>
        <span class="badge-tr" title="${{esc(rd.tip)}}" aria-label="${{esc(rd.tip)}}">${{esc(rd.label)}}</span>
        ${{item.images.length ? `<span class="badge-br">${{item.images.length}} ${{item.images.length === 1 ? "photo" : "photos"}}</span>` : ""}}
      </div>
      ${{thumbs}}
      <div class="card-body">
        <div class="price-row">
          <div><span class="rent-figure">${{fmtMoney(item.total_rent)}}/mo</span><span class="maint-text">${{fmtMaint(item.maintenance)}}</span></div>
          <span class="type-tag">1BHK</span>
        </div>
        <h3>${{esc(item.title)}}</h3>
        <dl class="facts">
          <div class="fact"><dt>Deposit</dt><dd>${{fmtDeposit(item.deposit)}}</dd></div>
          <div class="fact"><dt>Area</dt><dd>${{esc(item.sqft || "Not listed")}}</dd></div>
          <div class="fact"><dt>Furnishing</dt><dd>${{esc(item.furnishing)}}</dd></div>
          <div class="fact"><dt>Possession</dt><dd title="${{esc(item.avail_raw)}}">${{esc(item.avail_label)}}</dd></div>
        </dl>
        ${{fmtMetaStrip(item) ? `<div class="meta-strip">${{esc(fmtMetaStrip(item))}}</div>` : ""}}
        ${{item.total_rent < 4000 ? `<div class="warn-note">Low rent: check that this is not a typo or shared bed.</div>` : ""}}
        ${{item.role === "broker" || item.role === "agent" ? `<div class="warn-note">${{fmtRole(item)}} listing${{item.pub_phone ? " - public phone: " + esc(item.pub_phone) : ""}}. Check brokerage fee.</div>` : ""}}
        <div class="card-footer">
          <span class="loc-meta">${{esc(locLine)}}</span>
          <div class="footer-links">
            ${{item.street_view_url ? `<a class="sv-link" href="${{esc(item.street_view_url)}}" target="_blank" rel="noopener noreferrer" title="${{esc(svTitle(item))}}">Street View</a>` : ""}}
            <a href="${{esc(item.url)}}" target="_blank" rel="noopener noreferrer">Open ad on ${{esc(item.source)}}</a>
          </div>
        </div>
      </div>
    </article>`;
  }}).join("");

  const moreBtn = document.getElementById("more-btn");
  const rem = items.length - visible.length;
  if (rem > 0) {{
    moreBtn.hidden = false;
    moreBtn.textContent = "Show " + Math.min(BATCH, rem) + " more (" + rem + " left)";
  }} else {{
    moreBtn.hidden = true;
  }}
}}

function resetFilters() {{
  state.decOnly = true;
  state.immOnly = true;
  state.scope = "all";
  state.loc = "all";
  state.source = "all";
  state.status = "all";
  state.maxRent = 15000;
  state.furn = "all";
  state.sort = "newest_photos";
  state.q = "";
  state.photosOnly = false;
  state.ownerOnly = false;
  state.limit = BATCH;

  const decBtn = document.getElementById("dec-toggle");
  decBtn.classList.add("active");
  decBtn.setAttribute("aria-pressed", "true");
  const immBtn = document.getElementById("imm-toggle");
  immBtn.classList.add("active");
  immBtn.setAttribute("aria-pressed", "true");
  document.querySelectorAll("[data-scope]").forEach(b => {{
    const on = b.dataset.scope === "all";
    b.classList.toggle("active", on);
    b.setAttribute("aria-pressed", String(on));
  }});
  document.querySelectorAll("[data-loc]").forEach(b => {{
    const on = b.dataset.loc === "all";
    b.classList.toggle("active", on);
    b.setAttribute("aria-pressed", String(on));
  }});
  document.getElementById("source-sel").value = "all";
  document.getElementById("status-sel").value = "all";
  document.getElementById("rent-sel").value = "15000";
  document.getElementById("furn-sel").value = "all";
  document.getElementById("sort-sel").value = "newest_photos";
  document.getElementById("search-input").value = "";
  document.getElementById("photos-only").checked = false;
  document.getElementById("owner-only").checked = false;
  render();
}}

const dlg = document.getElementById("viewer");
let dlgItem = null;
let dlgIdx = 0;

function showDlgPhoto() {{
  const stage = document.getElementById("dlg-stage");
  const counter = document.getElementById("dlg-counter");
  const prevBtn = document.getElementById("dlg-prev");
  const nextBtn = document.getElementById("dlg-next");
  if (!dlgItem || !dlgItem.images.length) {{
    stage.innerHTML = `<div class="dlg-fallback">No photos attached to this ad. Open the original post on ${{esc(dlgItem ? dlgItem.source : "the source site")}} for more details.</div>`;
    counter.textContent = "Photo 0 of 0";
    prevBtn.disabled = true;
    nextBtn.disabled = true;
    return;
  }}
  const total = dlgItem.images.length;
  dlgIdx = (dlgIdx + total) % total;
  const src = dlgItem.images[dlgIdx];
  stage.innerHTML = `<img src="${{esc(src)}}" alt="${{esc(dlgItem.title)}} photo ${{dlgIdx + 1}}">`;
  const img = stage.querySelector("img");
  img.addEventListener("error", () => {{
    stage.innerHTML = `<div class="dlg-fallback">Photo could not load from ${{esc(dlgItem.source)}}. Open the original ad to view it.</div>`;
  }}, {{ once: true }});
  counter.textContent = "Photo " + (dlgIdx + 1) + " of " + total;
  prevBtn.disabled = total <= 1;
  nextBtn.disabled = total <= 1;
}}

function openViewer(id, idx) {{
  const item = DATA.find(x => x.id === id);
  if (!item) return;
  dlgItem = item;
  dlgIdx = Number(idx || 0);
  const rd = relDate(item);
  document.getElementById("dlg-title").textContent = item.title;
  document.getElementById("dlg-facts").innerHTML = `
    <div class="fact"><dt>Total rent</dt><dd>${{fmtMoney(item.total_rent)}}/mo</dd></div>
    <div class="fact"><dt>Deposit</dt><dd>${{fmtDeposit(item.deposit)}}</dd></div>
    <div class="fact"><dt>Area</dt><dd>${{esc(item.sqft || "Not listed")}}</dd></div>
    <div class="fact"><dt>Furnishing</dt><dd>${{esc(item.furnishing)}}</dd></div>
    <div class="fact"><dt>Tenant</dt><dd>${{esc(item.tenant)}}</dd></div>
    <div class="fact"><dt>Possession</dt><dd>${{esc(item.avail_label)}} (${{esc(item.avail_raw)}})</dd></div>
    <div class="fact"><dt>Posted</dt><dd>${{esc(rd.label)}} (${{esc(rd.tip.replace("Posted ", ""))}})</dd></div>
    <div class="fact"><dt>Listed by</dt><dd>${{esc(fmtRole(item))}}${{item.pub_name ? " - " + esc(item.pub_name) : ""}}</dd></div>
    ${{item.pub_phone ? `<div class="fact"><dt>Public phone</dt><dd>${{esc(item.pub_phone)}}</dd></div>` : `<div class="fact"><dt>Contact</dt><dd>${{item.contact_gate === "gated_behind_login" ? "Login on site" : "Check ad"}}</dd></div>`}}
    ${{item.floor_label ? `<div class="fact"><dt>Floor</dt><dd>${{esc(item.floor_label)}}</dd></div>` : ""}}
    ${{item.bathrooms ? `<div class="fact"><dt>Bathrooms</dt><dd>${{esc(item.bathrooms)}}</dd></div>` : ""}}
    ${{item.balconies ? `<div class="fact"><dt>Balconies</dt><dd>${{esc(item.balconies)}}</dd></div>` : ""}}
    ${{item.parking ? `<div class="fact"><dt>Parking</dt><dd>${{esc(item.parking)}}</dd></div>` : ""}}
    ${{item.water ? `<div class="fact"><dt>Water</dt><dd>${{esc(item.water)}}</dd></div>` : ""}}
    ${{item.facing ? `<div class="fact"><dt>Facing</dt><dd>${{esc(item.facing)}}</dd></div>` : ""}}
    ${{item.age !== null && item.age !== undefined ? `<div class="fact"><dt>Age</dt><dd>${{esc(item.age)}} yrs</dd></div>` : ""}}
    ${{item.btype ? `<div class="fact"><dt>Type</dt><dd>${{esc(item.btype)}}</dd></div>` : ""}}
    ${{item.lat !== null && item.lat !== undefined && item.lng !== null && item.lng !== undefined ? `<div class="fact"><dt>Map pin</dt><dd>${{esc(fmtPinPrecision(item.loc_precision))}}</dd></div>` : ""}}
    ${{item.street ? `<div class="fact"><dt>Street</dt><dd>${{esc(item.street)}}</dd></div>` : ""}}
    <div class="fact"><dt>Source</dt><dd>${{esc(item.source)}}</dd></div>`;
  const amEl = document.getElementById("dlg-amenities");
  if (item.amenities && item.amenities.length) {{
    amEl.hidden = false;
    amEl.innerHTML = item.amenities.map(a => `<span class="amenity-pill">${{esc(a)}}</span>`).join("");
  }} else {{
    amEl.hidden = true;
  }}
  const descEl = document.getElementById("dlg-desc");
  if (item.desc) {{
    descEl.hidden = false;
    descEl.textContent = item.desc;
  }} else {{
    descEl.hidden = true;
  }}
  const obs = document.getElementById("dlg-obs");
  const obsParts = [];
  if (item.rec_obs) obsParts.push("Photo inspection: " + item.rec_obs);
  if (item.rec_sv_obs) obsParts.push("Street view: " + item.rec_sv_obs);
  if (item.rec_checklist) {{
    const c = item.rec_checklist;
    obsParts.push("Checklist: windows and airflow " + c.windows + "/10, cleanliness " + c.cleanliness + "/10, area " + c.area + "/10, surroundings " + c.surroundings + "/10, value and fit " + c.value_fit + "/10. Weighted " + item.rec_score + "/100.");
  }}
  if (obsParts.length) {{
    obs.hidden = false;
    obs.textContent = obsParts.join("\\n\\n");
  }} else if (item.note) {{
    obs.hidden = false;
    obs.textContent = "Note: " + item.note;
  }} else {{
    obs.hidden = true;
  }}
  const svWrap = document.getElementById("dlg-sv");
  if (item.sv_img && item.street_view_url) {{
    svWrap.hidden = false;
    const svImg = document.getElementById("dlg-sv-img");
    svImg.src = item.sv_img;
    svImg.alt = "Google Street View near " + item.title;
    document.getElementById("dlg-sv-label").textContent = "Google Street View" + (item.sv_date ? " - " + item.sv_date : "") + " (" + fmtPinPrecision(item.loc_precision) + ")";
    document.getElementById("dlg-sv-open").href = item.street_view_url;
  }} else {{
    svWrap.hidden = true;
  }}
  const mapsLink = document.getElementById("dlg-maps");
  if (item.google_maps_url) {{
    mapsLink.hidden = false;
    mapsLink.href = item.google_maps_url;
  }} else {{
    mapsLink.hidden = true;
  }}
  const svLink = document.getElementById("dlg-streetview");
  if (item.street_view_url) {{
    svLink.hidden = false;
    svLink.href = item.street_view_url;
    svLink.title = svTitle(item);
  }} else {{
    svLink.hidden = true;
  }}
  const link = document.getElementById("dlg-link");
  link.href = item.url;
  link.textContent = "Open original ad on " + item.source;
  showDlgPhoto();
  dlg.showModal();
}}

document.addEventListener("click", e => {{
  const trigger = e.target.closest("[data-open]");
  if (trigger) {{
    openViewer(trigger.dataset.open, trigger.dataset.idx);
  }}
}});
document.getElementById("dlg-close").addEventListener("click", () => dlg.close());
document.getElementById("dlg-prev").addEventListener("click", () => {{ dlgIdx--; showDlgPhoto(); }});
document.getElementById("dlg-next").addEventListener("click", () => {{ dlgIdx++; showDlgPhoto(); }});
dlg.addEventListener("click", e => {{ if (e.target === dlg) dlg.close(); }});
dlg.addEventListener("keydown", e => {{
  if (e.key === "ArrowLeft") {{ dlgIdx--; showDlgPhoto(); }}
  else if (e.key === "ArrowRight") {{ dlgIdx++; showDlgPhoto(); }}
}});

document.getElementById("dec-toggle").addEventListener("click", e => {{
  state.decOnly = !state.decOnly;
  e.currentTarget.classList.toggle("active", state.decOnly);
  e.currentTarget.setAttribute("aria-pressed", String(state.decOnly));
  state.limit = BATCH;
  render();
}});
document.getElementById("imm-toggle").addEventListener("click", e => {{
  state.immOnly = !state.immOnly;
  e.currentTarget.classList.toggle("active", state.immOnly);
  e.currentTarget.setAttribute("aria-pressed", String(state.immOnly));
  state.limit = BATCH;
  render();
}});
document.querySelectorAll("[data-scope]").forEach(btn => {{
  btn.addEventListener("click", () => {{
    state.scope = btn.dataset.scope;
    document.querySelectorAll("[data-scope]").forEach(b => {{
      const on = b === btn;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", String(on));
    }});
    state.limit = BATCH;
    render();
  }});
}});
document.querySelectorAll("[data-loc]").forEach(btn => {{
  btn.addEventListener("click", () => {{
    state.loc = btn.dataset.loc;
    document.querySelectorAll("[data-loc]").forEach(b => {{
      const on = b === btn;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", String(on));
    }});
    state.limit = BATCH;
    render();
  }});
}});
document.getElementById("source-sel").addEventListener("change", e => {{ state.source = e.target.value; state.limit = BATCH; render(); }});
document.getElementById("status-sel").addEventListener("change", e => {{ state.status = e.target.value; state.limit = BATCH; render(); }});
document.getElementById("rent-sel").addEventListener("change", e => {{ state.maxRent = Number(e.target.value); state.limit = BATCH; render(); }});
document.getElementById("furn-sel").addEventListener("change", e => {{ state.furn = e.target.value; state.limit = BATCH; render(); }});
document.getElementById("sort-sel").addEventListener("change", e => {{ state.sort = e.target.value; render(); }});
document.getElementById("search-input").addEventListener("input", e => {{ state.q = e.target.value; state.limit = BATCH; render(); }});
document.getElementById("photos-only").addEventListener("change", e => {{ state.photosOnly = e.target.checked; state.limit = BATCH; render(); }});
document.getElementById("owner-only").addEventListener("change", e => {{ state.ownerOnly = e.target.checked; state.limit = BATCH; render(); }});
document.getElementById("reset-btn").addEventListener("click", resetFilters);
document.getElementById("more-btn").addEventListener("click", () => {{ state.limit += BATCH; render(); }});

renderRecs();
render();
</script>
</body>
</html>
"""
    OUTPUT_HTML.write_text(html, encoding="utf-8")
    print(f"Wrote {OUTPUT_HTML}")
    print(f"1BHK non-shared: {total_count} (excl. {len(EXCLUDED_IDS)} geocoding anomalies)")
    print(f"December 2026: {dec_count} ({dec_photo_count} with photos)")
    print(f"Scopes: target={target_count}, nearby={nearby_count}, extended={extended_count}")
    print(f"Recommended picks included: {sum(1 for r in items if r['rec_rank'] is not None)}")


if __name__ == "__main__":
    main()
