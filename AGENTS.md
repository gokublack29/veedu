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

## House visit checklist and ranking

Score every candidate 0-10 on each category, then weight them: windows and airflow 35%, cleanliness 20%, area 15%, surroundings 15%, value and fit 15%.
Shortlist only after checking photos, street view, live metadata, and the exact unit in person.
Reject any candidate that scores 3/10 or less on windows and airflow or on surroundings unless it is kept as a clearly labelled fallback.

### Windows and airflow (35%)

- Cross-ventilation: openable windows on at least two sides of the house, ideally opposite sides, so air moves through instead of stopping at one wall.
- Window size and daylight: every room needs a usable window, not one tiny high vent; target at least 15% openable window area against floor area, with the bedroom and living room getting the largest openings.
- Operability: windows should open smoothly, stay open on their own, and have working grilles and insect mesh; sealed glass or fixed panes do not count as ventilation.
- Wind quality: stand inside for two minutes with doors and windows open and check for a real cross breeze, dead corners, stale cooking smell, and whether neighbouring walls block the wind.
- Floor and height: higher floors and corner units usually get better breeze; check ceiling height (10 ft or more is comfortable), ceiling fans, and balcony or corridor openings.
- Exhaust and damp: kitchen and bathroom need working exhaust fans or openable windows, and there should be no suction problem when doors are closed.
- Damp check: inspect ceiling corners, bathroom walls, window sills, and behind wardrobes for mould, peeling paint, water streaks, or a musty smell.

### Cleanliness and condition (20%)

- Walls, ceilings, and floors: no damp patches, cracks, seepage lines, stains, or peeling paint.
- Kitchen: no grease film, cockroach marks, blocked drain, or stained counter; check sink drainage and water pressure.
- Bathroom: no black mould, yellow stains, blocked drain, weak flush, or bad smell; confirm running water and geyser point.
- Water: ask whether the overhead tank and sump are cleaned regularly, and check the water for smell, colour, and pressure.
- Pests and smells: look for rat droppings, lizard marks, ant trails, termite damage, or persistent sewer smell.
- Upkeep: confirm who repairs plumbing, electrical, and painting, and whether maintenance covers water and common areas.

### Area quality (15%)

- Street character: quiet residential lane, good lighting, walkable road, and no constant heavy traffic or honking.
- Daily needs: nearby bus stop, Metro or MRTS, grocery, pharmacy, hospital, and food options within walking distance.
- Water logging and flooding: check the road level against the house plinth, ask neighbours about monsoon flooding, and confirm drainage is clear.
- Utilities: confirm Corporation water vs borewell, EB meter, power backup, and mobile signal inside the house.
- Noise and dust: visit at rush hour and check for truck noise, workshop dust, loudspeakers, and early morning market activity.

### Surroundings and non-slum check (15%)

- Street view pre-check: review at least three headings around the listing in Google Street View before visiting; reject if the lane is lined with tarpaulin sheds, open drains, garbage dumps, or encroachments.
- Slum-like signs: no clustered temporary housing, plastic sheet roofs, open sewage, dumped waste, abandoned plots, or stray animal piles near the entrance.
- Neighbour upkeep: check painted houses, compound walls, clean gates, parked vehicles, and whether the lane feels safe after dark.
- Air and odour: avoid locations next to fish or meat markets, poultry shops, garbage transfer points, diesel depots, or busy commercial strips unless rent and ventilation clearly compensate.
- Walk the lane at night: check lighting, security, street activity, and whether the approach road is clean and easy to walk.

### Value and fit (15%)

- Rent and deposit: compare total rent per sqft, deposit multiplier, maintenance, and total move-in cash; flag any deposit above three months of rent.
- Lease fit: confirm tenant rules in writing (bachelor, family, single women, member cap) because listing tags can conflict with owner notes.
- Size and floor: verify carpet area against the ad, and check floor level, lift, parking, and age.
- Water and amenities: confirm Corporation water or borewell, parking, power backup, gas pipeline, and rainwater harvesting where claimed.
- Listing health: prefer owner-listed, live-active listings with clear photos and immediate possession; skip listings with missing deposit, missing bathroom photos, or unclear ownership until confirmed on a call.

### Ranking and visit rules

- Overall score = windows x 3.5 + cleanliness x 2 + area x 1.5 + surroundings x 1.5 + value_fit x 1.5, out of 100.
- Visit candidates scoring 70 or above first, and keep 60 to 69 as backups only if windows and cleanliness are strong.
- A score of 3 or less on windows and airflow is a rejection unless the unit is only a fallback and you inspect it in person.
- Save per-listing scores, photo evidence, street view evidence, and data evidence in `data/recommended_1bhk.json`.
- Store one composite street view image per shortlist listing in `data/streetview/{id}.jpg` and wire it through `data/locations_1bhk.json`.
- Rebuild `verified_rentals.html` with `uv run python scripts/build_1bhk.py` after changing the shortlist or scores.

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
