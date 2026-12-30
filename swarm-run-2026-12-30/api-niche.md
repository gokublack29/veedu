# Niche rental API specs and findings (30 Dec 2026)

Seven rental sites were checked with `api-anything` and direct read-only probes for Chennai bachelor rentals at or under Rs 15,000 per month with deposit at or under Rs 50,000 in Guindy, Adambakkam, Velachery, Virugambakkam, and Saligramam.
No logins, owner contact requests, writes, or CAPTCHA bypasses were used.

## Site scorecard

| Site | Status | API or data source | Saved op | Verify tier / ms | Target matches |
| --- | --- | --- | --- | --- | --- |
| NoBroker | PASS | `GET https://www.nobroker.in/api/v3/multi/property/RENT/filter` | `nobroker.search_rentals` | 1 / 1008 ms | Not bulk-scraped here (background script owns sweep) |
| OLX | PASS | `GET https://api.olx.in/relevance/v4/search` | `olx.search_rentals` | 1 / 7625 ms | Existing user spec verified healthy |
| NestRiqo | PASS | `GET https://www.nestriqo.com/api/listings/map` | `nestriqo.map_listings` | 1 / 1322 ms | 0 of 30 Chennai listings in target localities |
| FindGhosla | PASS | `data.findghosla.com/{manifest,places,pins}/chennai`, Supabase `Property_Posted`, SSR locality pages | `findghosla.search_places`, `findghosla.ssr_locality` | 1 / 767 ms, 1 / 539 ms | 2 `verified_active` + 1 `leads_missing_deposit` (direct posts within 2.6 km) |
| SquareYards | PASS | SSR HTML `article.listing-card` and `application/ld+json` (`Apartment`, `RentAction`) | `squareyards.search_locality` | 1 / 1515 ms | 0 cards at or under Rs 15,000 in target localities |
| ChennaiRents | PASS_EMPTY | `GET https://hnnkhmfrpwdrkkjbgckv.supabase.co/rest/v1/pins_public?select=*` | Not saved (empty target market) | n/a | 0 of 4 active Chennai listings in target localities |
| Commonfloor | BLOCKED | `https://www.commonfloor.com/chennai-property/for-rent` | None | n/a | Stopped on reCAPTCHA challenge page (`cmy9uu0ev`) |

All four new specs (`nobroker.json`, `nestriqo.json`, `findghosla.json`, `squareyards.json`) passed cookie and auth header checks and are saved under `C:/Users/rjaya/.api-anything/sites/`.
Isolated Chrome captures ran under `$env:TEMP\aa-api-niche` to avoid profile locks with parallel agents.

## FindGhosla Chennai pin index

FindGhosla publishes a public, zero-auth geohash pin index (`manifest/chennai`, built `2026-12-30T06:57:15.978Z`) with 37,977 Chennai rental pins across 11 sources.
Reading the 87 cells within 2.2 km of the five target localities returned 6,471 raw pins.
After filtering to rent up to Rs 15,000, non-PG, and bachelor allowed or unstated (plus deposit at or under Rs 50,000 when stated), the index shows 375 deposit-stated matches and 280 missing-deposit matches.

| Breakdown | Count |
| --- | --- |
| NoBroker | 277 |
| OLX | 153 |
| 99acres | 103 |
| Magicbricks | 89 |
| Housing.com | 33 |
| Velachery | 165 |
| Saligramam | 164 |
| Virugambakkam | 133 |
| Guindy | 101 |
| Adambakkam | 92 |

Fetching the card and detail JSON files requires a token from `POST https://data.findghosla.com/session`.
Direct requests to that endpoint returned HTTP 403, so no bypass was attempted and those 655 index pins are reported here as coverage counts only rather than listing records.

## Direct listings saved to api-niche.json

Querying FindGhosla's public `Property_Posted` table for `Full House` listings up to Rs 15,000 inside the Chennai target bounding box returned 19 rows.
Sixteen rows were excluded: 10 outside 2.6 km, 2 ladies-only, 2 family-only, and 2 with deposit above Rs 50,000.

| Status | Nearest target (distance) | Area | Rent | Deposit | Tenant | Furnishing | Posted | Live photos | URL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `verified_active` | Guindy (1.24 km) | Near Bougainvillea | Rs 13,000 | Rs 50,000 | Anyone | Fully Furnished | Dec 04, 2026 | 0 (5 FB CDN links expired with HTTP 403) | https://findghosla.com/1-bhk-independent-house-for-rent-in-saidapet-chennai-3sb23h |
| `verified_active` | Guindy (2.55 km) | Kotturpuram | Rs 9,500 | Rs 19,000 | Male | Un Furnished | Nov 27, 2026 | 3 HTTP 200 photos | https://findghosla.com/flats-for-rent-in-guindy-chennai |
| `leads_missing_deposit` | Adambakkam (2.32 km) | Puzhuthivakkam | Rs 15,000 | Not stated | Anyone | Semi Furnished | Aug 30, 2026 | 0 (5 FB CDN links expired with HTTP 403) | https://findghosla.com/flats-for-rent-in-adambakkam-chennai |

Generated OG card images (`/og/*.jpg`, served as `image/png`) were excluded from `cover_image` and `images`.
Every retained image URL returned HTTP 200 with an `image/*` content type.

## Site notes

- NestRiqo returns `rentMonthly` in paise, so divide by 100 for INR; all 30 Chennai listings were outside the five target localities, and the three at or under Rs 15,000 were in Rathinamangalam (Rs 12,000), Pallavaram (Rs 15,000), and Kolapakkam (Rs 15,000).
- SquareYards locality pages returned 25 to 28 cards each, with only 6 exact-locality cards across the five targets (Guindy 1, Velachery 3, Saligramam 2, Adambakkam 0, Virugambakkam 0), none at or under Rs 15,000.
- ChennaiRents (`pins_public`) is mostly crowdsourced rent reports (129 pins total) with only 4 listings flagged `is_listing=true` (OMR, Anna Nagar, and two Rs 30,000 family listings).
- Commonfloor served a reCAPTCHA challenge page on the first capture, so probing stopped immediately.
- Machine-readable output is in [api-niche.json](file:///C:/Users/rjaya/Desktop/currently-working-projects/veedu/swarm-run-2026-12-30/api-niche.json).
