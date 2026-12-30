# Magicbricks API Reverse-Engineering & Chennai Bachelor Rental Scrape

Status: **PASS**
Source: Magicbricks (`window.SERVER_PRELOADED_STATE_.searchResult` SSR JSON, `minTier: 1` direct HTTP)
Generated: 2026-12-30

## api-anything Setup & Verification

- Site spec saved: `C:/Users/rjaya/.api-anything/sites/magicbricks.json`
- Registered op: `magicbricks searchRentBySlug`
- Trigger: `https://www.magicbricks.com/property-for-rent-in-{locality}-chennai-pppfr`
- Extraction: `--embedded 'window\.SERVER_PRELOADED_STATE_\s*=\s*([[{])' --extract searchResult`
- Examples used: `velachery`, `guindy` (0 warnings, `minTier: 1`)
- Verify result: `{"ok":true,"results":[{"site":"magicbricks","op":"searchRentBySlug","ok":true,"class":"ok","tier":1,"ms":1169}]}`
- Extra test call: `api-anything call magicbricks searchRentBySlug locality=adambakkam` returned `ok: true, tier: 1` (26 items in 2826 ms).
- Pagination & internal API finding: `/mbsrp/propertySearch.html` returned a maintenance placeholder (`We'll be back soon!`) on direct GET.
- Per-locality filtered SSR (`?cityName=Chennai&Locality={loc}&BudgetMax=15000`) returned `pages=1` for every single one of the 5 target localities, totaling 64 unique listings.
- A multi-locality query reported `resultCount=64`, and additional sweeps with `sort=date_desc`, `bedroom=1`, `bedroom=2`, `proptype=Residential-House,...`, and `tenantPrefer=B` all added 0 new IDs.
- Note on filtered op: `api-anything`'s credential guard blocks saving `?cityName=Chennai&Locality=...` because Magicbricks writes `cityNameCookie`, `cityNameTTvl`, `firstLocality`, and `localityNameCookie` cookies matching the query values.

## Summary Counts

- Total unique raw listings collected: **64** (18 commercial, 46 residential)
- `verified_active` (bachelor-allowed, total rent <= Rs 15,000, deposit <= Rs 50,000): **7** (6/7 with photos)
- `leads_missing_deposit` (bachelor-allowed, total rent <= Rs 15,000, deposit unstated): **15** (5/15 with photos)
- Excluded: **42**
- Total clean HTTPS property photos across qualified listings: **54**

| Locality | Raw Residential | Verified Active | Leads (Missing Deposit) |
| --- | ---: | ---: | ---: |
| Guindy | 9 | 1 | 2 |
| Adambakkam | 12 | 4 | 4 |
| Velachery | 15 | 2 | 6 |
| Virugambakkam | 4 | 0 | 0 |
| Saligramam | 6 | 0 | 3 |

## Verified Active Listings

| ID | Locality | Sub-locality | BHK | Rent | Maint | Total | Deposit | Tenant | Photos | Posted | URL |
| --- | --- | --- | --- | ---: | --- | ---: | ---: | --- | ---: | --- | --- |
| 87976149 | Adambakkam | Nilamangai Nagar | Studio | 9000 | Unstated | 9000 | 9000 | Bachelors/Family | 5 | 2026-12-22 | https://www.magicbricks.com/propertyDetails/2400-Sq-ft-Studio-Apartment-FOR-Rent-Nilamangai-Nagar-in-Chennai&id=4d423837393736313439 |
| 86332535 | Adambakkam | Adambakkam | 1 BHK | 10000 | Unstated | 10000 | 50000 | Bachelors/Family | 6 | 2026-10-17 | https://www.magicbricks.com/propertyDetails/1-BHK-850-Sq-ft-Multistorey-Apartment-FOR-Rent-Adambakkam-in-Chennai&id=4d423836333332353335 |
| 87168329 | Adambakkam | Nilamangai Nagar | 1 BHK | 10000 | Rs 300/month | 10300 | 40000 | Bachelors/Family | 6 | 2026-10-29 | https://www.magicbricks.com/propertyDetails/1-BHK-300-Sq-ft-Residential-House-FOR-Rent-Nilamangai-Nagar-in-Chennai&id=4d423837313638333239 |
| 58103881 | Adambakkam | Netaji Colony | 1 BHK | 13000 | Rs 500/month | 13500 | 40000 | Bachelors/Family | 6 | 2026-10-22 | https://www.magicbricks.com/propertyDetails/1-BHK-400-Sq-ft-Residential-House-FOR-Rent-Netaji-Colony-in-Chennai&id=4d423538313033383831 |
| 69990733 | Guindy | Guindy | 1 BHK | 7000 | Rs 0 (None/Included) | 7000 | 5000 | Bachelors/Family | 3 | 2026-12-20 | https://www.magicbricks.com/propertyDetails/1-BHK-200-Sq-ft-Residential-House-FOR-Rent-Guindy-in-Chennai&id=4d423639393930373333 |
| 87811795 | Velachery | Velachery West | 1 BHK | 10000 | Unstated | 10000 | 40000 | Bachelors/Family | 0 | 2026-12-11 | https://www.magicbricks.com/propertyDetails/1-BHK-400-Sq-ft-Residential-House-FOR-Rent-Velachery-West-in-Chennai&id=4d423837383131373935 |
| 86877757 | Velachery | Velachery | 1 BHK | 13000 | Rs 0 (None/Included) | 13000 | 50000 | Bachelors/Family | 4 | 2026-12-14 | https://www.magicbricks.com/propertyDetails/1-BHK-430-Sq-ft-Residential-House-FOR-Rent-Velachery-in-Chennai&id=4d423836383737373537 |

## Leads Missing Deposit

| ID | Locality | Sub-locality | BHK | Rent | Maint | Total | Tenant | Photos | Posted | URL |
| --- | --- | --- | --- | ---: | --- | ---: | --- | ---: | --- | --- |
| 6593790 | Adambakkam | Adambakkam | 3 BHK | 9000 | Unstated | 9000 | Bachelors/Family | 0 | 2026-11-21 | https://www.magicbricks.com/propertyDetails/3-BHK-900-Sq-ft-Residential-House-FOR-Rent-Adambakkam-in-Chennai&id=4d4236353933373930 |
| 15091435 | Adambakkam | Adambakkam | 2 BHK | 10000 | Unstated | 10000 | Bachelors | 0 | 2026-10-31 | https://www.magicbricks.com/propertyDetails/2-BHK-760-Sq-ft-Residential-House-FOR-Rent-Adambakkam-in-Chennai&id=4d423135303931343335 |
| 87904559 | Adambakkam | Surendra Nagar | 1 BHK | 12000 | Unstated | 12000 | Bachelors/Family | 0 | 2026-12-17 | https://www.magicbricks.com/propertyDetails/1-BHK-650-Sq-ft-Residential-House-FOR-Rent-Surendra-Nagar-in-Chennai&id=4d423837393034353539 |
| 38506853 | Adambakkam | Adambakkam | 1 BHK | 15000 | Unstated | 15000 | Bachelors/Family | 0 | 2026-11-21 | https://www.magicbricks.com/propertyDetails/1-BHK-500-Sq-ft-Residential-House-FOR-Rent-Adambakkam-in-Chennai&id=4d423338353036383533 |
| 87402991 | Guindy | Guindy | 2 BHK | 6000 | Unstated | 6000 | Bachelors/Family | 10 | 2026-11-16 | https://www.magicbricks.com/propertyDetails/2-BHK-1000-Sq-ft-Residential-House-FOR-Rent-Guindy-in-Chennai&id=4d423837343032393931 |
| 61117783 | Guindy | Ekkatuthangal | 1 BHK | 7500 | Unstated | 7500 | Bachelors/Family | 0 | 2026-12-23 | https://www.magicbricks.com/propertyDetails/1-BHK-300-Sq-ft-Residential-House-FOR-Rent-Ekkatuthangal-in-Chennai&id=4d423631313137373833 |
| 87376499 | Saligramam | Saligramam | 1 BHK | 10000 | Rs 1000/month | 11000 | Bachelors/Family | 0 | 2026-11-14 | https://www.magicbricks.com/propertyDetails/1-BHK-600-Sq-ft-Residential-House-FOR-Rent-Saligramam-in-Chennai&id=4d423837333736343939 |
| 87552955 | Saligramam | Nehru Nagar Saligramam | 1 BHK | 14000 | Unstated | 14000 | Bachelors/Family | 1 | 2026-11-25 | https://www.magicbricks.com/propertyDetails/1-BHK-800-Sq-ft-Residential-House-FOR-Rent-Nehru-Nagar-Saligramam-in-Chennai&id=4d423837353532393535 |
| 87715849 | Saligramam | Saligramam | 1 BHK | 15000 | Unstated | 15000 | Bachelors/Family | 0 | 2026-12-05 | https://www.magicbricks.com/propertyDetails/1-BHK-600-Sq-ft-Residential-House-FOR-Rent-Saligramam-in-Chennai&id=4d423837373135383439 |
| 88036759 | Velachery | TNHB Colony Velachery | 1 BHK | 4800 | Unstated | 4800 | Bachelors/Family | 2 | 2026-12-26 | https://www.magicbricks.com/propertyDetails/1-BHK-200-Sq-ft-Residential-House-FOR-Rent-TNHB-Colony-Velachery-in-Chennai&id=4d423838303336373539 |
| 77128587 | Velachery | Venkateswara Nagar Velachery | 2 BHK | 10000 | Unstated | 10000 | Bachelors/Family | 4 | 2026-10-30 | https://www.magicbricks.com/propertyDetails/2-BHK-600-Sq-ft-Residential-House-FOR-Rent-Venkateswara-Nagar-Velachery-in-Chennai&id=4d423737313238353837 |
| 87614153 | Velachery | Devi Karumariamman Nagar Velachery | 1 BHK | 12000 | Unstated | 12000 | Bachelors/Family | 0 | 2026-11-29 | https://www.magicbricks.com/propertyDetails/1-BHK-300-Sq-ft-Residential-House-FOR-Rent-Devi-Karumariamman-Nagar-Velachery-in-Chennai&id=4d423837363134313533 |
| 35478181 | Velachery | Velachery | 2 BHK | 14500 | Unstated | 14500 | Bachelors/Family | 0 | 2026-11-20 | https://www.magicbricks.com/propertyDetails/2-BHK-785-Sq-ft-Multistorey-Apartment-FOR-Rent-Velachery-in-Chennai&id=4d423335343738313831 |
| 86535369 | Velachery | Velachery | 2 BHK | 15000 | Unstated | 15000 | Bachelors/Family | 0 | 2026-12-29 | https://www.magicbricks.com/propertyDetails/2-BHK-600-Sq-ft-Residential-House-FOR-Rent-Velachery-in-Chennai&id=4d423836353335333639 |
| 55568169 | Velachery | Velachery | 2 BHK | 15000 | Unstated | 15000 | Bachelors/Family | 7 | 2026-11-02 | https://www.magicbricks.com/propertyDetails/2-BHK-850-Sq-ft-Builder-Floor-Apartment-FOR-Rent-Velachery-in-Chennai&id=4d423535353638313639 |

## Excluded Breakdown

- `call_for_price_or_missing_rent`: 11
- `commercial_property`: 18
- `deposit_over_50000`: 6
- `family_only`: 3
- `ladies_only`: 1
- `total_rent_with_maint_over_15000`: 3

Key text-based exclusions caught:
- `49246249` (Lakshmi Nagar Velachery, Rs 11,000, dep Rs 45,000): description says "Searching for decent bachelor girls or small family" (`ladies_only`).
- `87843071` (MGR Nagar Velachery, Rs 15,000 + Rs 500 maint, dep Rs 50,000): total rent Rs 15,500 exceeds Rs 15,000 (`total_rent_with_maint_over_15000`).
- `88069457`, `74060425`, `87702867`: `tenantsPreference: Family` and `bachelor: N` (`family_only`).
