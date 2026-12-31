# Veedu agent guide

Local Chennai rental explorer built as standalone HTML files from scraped listing snapshots.
Two pages ship at the repo root: `verified_rentals.html` (non-shared 1BHK explorer) and `chennai_rent_map.html` (full OLX Leaflet map).

## Repo layout

| Path | Role |
| --- | --- |
| `index.html` | Landing redirect to `chennai_rent_map.html` |
| `verified_rentals.html` | Standalone 1BHK explorer built by `scripts/build_1bhk.py` |
| `chennai_rent_map.html` | Leaflet map of Chennai OLX rentals built by `scripts/olx_rent.py` |
| `COPY.md`, `DESIGN.md`, `PRODUCT.md` | Locked copy, visual tokens, and product scope |
| `data/verified_rentals.json` | Multi-site rental snapshot (714 records) |
| `data/recommended_1bhk.json` | Curated 1BHK shortlist with photo inspection notes |
| `data/chennai_rent.json`, `data/chennai_rent.csv` | Full OLX records and spreadsheet export |
| `scripts/build_1bhk.py` | Active builder for `verified_rentals.html` |
| `scripts/olx_rent.py` | Active OLX scraper and map builder (stdlib only) |
| `scripts/build_extensive.py` | Legacy multi-site builder |
| `scripts/scrape_nobroker_all.py`, `scripts/scrape_olx_all.py` | Source scrapers |
| `docs/chennai_rental_search_2026-12-30.md` | Search notes and locality findings |
| `docs/api/` | API notes and sample payloads for 99acres, Housing.com, Magicbricks, and niche sites |
| `archive/`, `.lavish/` | Gitignored local scratch and old snapshots; leave untouched unless asked |

## Active commands

Rebuild the 1BHK explorer:

```powershell
uv run python scripts/build_1bhk.py
```

Rebuild the OLX map and data files:

```powershell
uv run scripts/olx_rent.py
```

Common flags for `scripts/olx_rent.py` are `--max-pages 2`, `--out-dir out`, and `--data-dir data`.

Check inline JavaScript syntax in `verified_rentals.html` after editing `scripts/build_1bhk.py`:

```powershell
$html = Get-Content -Raw verified_rentals.html
$js = [regex]::Match($html, '<script>([\s\S]*?)</script>').Groups[1].Value
$tmp = [System.IO.Path]::GetTempFileName() + '.js'
Set-Content -Path $tmp -Value $js -Encoding UTF8
node --check $tmp
Remove-Item $tmp
```

## Rental criteria for `verified_rentals.html`

- Keep non-shared `1BHK` houses only.
- Exclude sharing rooms, PGs, 1RK, 2BHK, and 3BHK+ listings.
- Enforce **immediate key possession**: keep listings with `available <= 2026-12-31` or availability text matching `"Immediately"` / `"Available now"`.
- Keep the `December 2026 only` posted filter active by default (`aria-pressed="true"`).
- Compute relative dates (`Today`, `1d ago`, `{n}d ago`, `{n}w ago`) against `SNAPSHOT_DATE = date(2026, 12, 31)` and put the exact date in the HTML `title` and `aria-label`.
- Add listings to `data/recommended_1bhk.json` only after checking both the structured record and the actual listing photos.
- Note real trade-offs on each shortlisted card.

## UI and copy rules

- Follow `COPY.md`, `DESIGN.md`, `website-clarity`, and `humanizer` when editing UI text or layout.
- Use warm stone neutrals (`#f4efe3` / `#fbf8f1` light, `#15120e` / `#1f1b15` dark) and a single terracotta accent (`#a94a16` light, `#e07b42` dark).
- Never use pure `#000000`, glassmorphism, neon glows, or decorative emojis.
- Use the native HTML `<dialog>` element for the photo and detail viewer.
- Keep transitions and animations under 300ms and honor `prefers-reduced-motion`.

## Data caveats and exclusions

- `EXCLUDED_IDS` in `scripts/build_1bhk.py` drops two Guduvanchery geocoding anomalies (`nb-8a9fbb8288665dc60188668585191881`, `nb-8aa9af75a2a62bfc01a2a65f0f280d1a`), so keep them excluded.
- Some Magicbricks dates are truncated to month only (for example `"Posted: Dec "`) and one 99acres date reads `"19th Dec, 20"`.
- `parse_posted_date` treats truncated December entries as month `2026-12` with `iso = None`.
- Placeholder values like Rs 1 deposits or rents under Rs 4,000 appear in source data, so surface them with `Confirm` or the low-rent warning note instead of hiding them silently.
- `scripts/build_extensive.py` is legacy and depends on `archive/swarm-2026-12-30` plus an external temp file (`C:\Users\rjaya\AppData\Local\Temp\opencode\chennai-rentals-20261230\blood-summary.json`).
- Do not run `scripts/build_extensive.py` expecting clean reproduction.

## Git and editing rules

- Use `uv` for all Python work (`uv run`, `uv add`, `uv sync`) and reuse `.venv`.
- Make small commits with one-line lowercase messages and no body.
- Never add an agent co-author trailer to commits.
- Never push unless the user asks.
- Never modify `archive/` or `.lavish/` unless the user asks.
- Do not write code comments.
