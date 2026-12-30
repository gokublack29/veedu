# Housing.com Chennai Bachelor Rental Scrape

- Status: PASS
- Endpoint: `https://mightyzeus.housing.com/api/gql` (GraphQL `typeAhead`, `searchResults`, `details`)
- Note: HTML pages on `housing.com/rent/...` returned Akamai HTTP 406 Security Alert (`0.548a6868.1798617882.11528ed5`); the GraphQL API responded HTTP 200 without login or bot gates.
- `api-anything` spec: `C:/Users/rjaya/.api-anything/sites/housing.json` (3/3 ops verified `ok: true, tier: 1`).
- Scraped at: `2026-12-30T08:18:56Z`
- Pages fetched: `75` (Chennai 1 RK `C1`, 1 BHK `C2`, 2 BHK `C4`, 50/page, >= 1 req/s)
- Unique Chennai 1 RK/1 BHK/2 BHK scanned: `3640`
- Target locality listings with rent <= 15,000 (initial match): `36`
- Full `details(...)` records fetched: `36`
- `verified_active` (stated deposit 1..50,000, bachelor allowed): `16` (1 with cover photo)
- `leads_missing_deposit` (deposit unstated or `Security='None'`, bachelor allowed): `7` (0 with cover photo)
- Total clean HTTPS property photo URLs: `4` (excluding `type: 'locality'` stock thumbnails)

## Audit notes

- Audited 8 listings initially parsed as `deposit: 0` via `api-anything call housing property_details`: all 8 showed `Security='None'` (blank owner entry rendered as `Rs 0` in template), so the 6 inside target localities were reclassified to `leads_missing_deposit` with `deposit: null`.
- Excluded 2 false-positive locality matches where owners typed another area in the building/address field (`21583668` Anakaputhur, `21697950` Chinnaiyan Chatram).
- `21674995` (Guindy, ₹1,500 rent / ₹1,500 deposit / 150 sqft) reflects exact API fields; verify price manually as it may be a typo for ₹15,000.
- Low photo count is genuine: audited free-tier owner listings returned `images: [{type: 'property', images: []}]` and `coverImage: null`.

## Counts by locality

| Locality | UUID | All prices (raw) | verified_active | leads_missing_deposit |
| --- | --- | ---: | ---: | ---: |
| Guindy | `ef5ee357bc2fa031d760` | 32 | 5 | 1 |
| Adambakkam | `3e1493f93effc48f9251` | 23 | 1 | 0 |
| Velachery | `06bdacd5409c94c7e0a0` | 110 | 7 | 6 |
| Virugambakkam | `dd1aeedc290b27a85400` | 9 | 2 | 0 |
| Saligramam | `ebf7e2f26cffdd765a02` | 11 | 1 | 0 |

## Exclusion breakdown

- `tenant_family_only`: 7
- `deposit_over_50k`: 2
- `total_rent_with_maint_over_15k`: 2
- `outside_target_locality_chinnaiyan_chatram`: 1
- `outside_target_locality_anakaputhur`: 1

## Verified active listings

| Locality | BHK | Rent | Maint | Total | Deposit | Tenant | Furnishing | Sqft | Photos | URL |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- | ---: | ---: | --- |
| Guindy | 1 BHK | 1500 | - | 1500 | 1500 | Not stated | Unfurnished | 150 | 0 | https://housing.com/rent/21674995-150-sqft-1-bhk-independent-house-on-rent-in-guindy-chennai |
| Guindy | 1 BHK | 5000 | - | 5000 | 10000 | Not stated | Semi Furnished | 250 | 0 | https://housing.com/rent/21718488-250-sqft-1-bhk-independent-house-on-rent-in-guindy-chennai |
| Saligramam | 1 RK | 6000 | - | 6000 | 12000 | Not stated | Fully Furnished | 450 | 0 | https://housing.com/rent/21566909-450-sqft-1-rk-studio-on-rent-in-saligramam-chennai |
| Virugambakkam | 1 BHK | 9500 | - | 9500 | 50000 | Not stated | Unfurnished | 350 | 0 | https://housing.com/rent/21664969-350-sqft-1-bhk-independent-house-on-rent-in-virugambakkam-chennai |
| Guindy | 1 RK | 10000 | - | 10000 | 5000 | Not stated | Unfurnished | 1000 | 0 | https://housing.com/rent/21413701-1000-sqft-1-rk-independent-house-on-rent-in-guindy-chennai |
| Guindy | 1 BHK | 10000 | - | 10000 | 10000 | Not stated | Unfurnished | 1000 | 0 | https://housing.com/rent/21745625-1000-sqft-1-bhk-independent-house-on-rent-in-guindy-chennai |
| Guindy | 1 BHK | 10000 | - | 10000 | 10000 | Not stated | Semi Furnished | 500 | 0 | https://housing.com/rent/21750424-500-sqft-1-bhk-independent-house-on-rent-in-guindy-chennai |
| Virugambakkam | 1 BHK | 10000 | - | 10000 | 10000 | Not stated | Unfurnished | 200 | 0 | https://housing.com/rent/21605165-200-sqft-1-bhk-duplex-on-rent-in-virugambakkam-chennai |
| Velachery | 1 BHK | 11000 | - | 11000 | 33000 | Not stated | Unfurnished | 450 | 0 | https://housing.com/rent/21429600-450-sqft-1-bhk-apartment-on-rent-in-velachery-chennai |
| Velachery | 1 BHK | 12000 | - | 12000 | 12000 | Not stated | Unfurnished | 2000 | 0 | https://housing.com/rent/21610913-2000-sqft-1-bhk-farm-house-on-rent-in-velachery-chennai |
| Velachery | 1 BHK | 12500 | - | 12500 | 50000 | Not stated | Unfurnished | 450 | 0 | https://housing.com/rent/21575756-450-sqft-1-bhk-independent-house-on-rent-in-velachery-chennai |
| Adambakkam | 1 BHK | 13000 | - | 13000 | 26000 | Not stated | Unfurnished | 1000 | 0 | https://housing.com/rent/21607044-1000-sqft-1-bhk-apartment-on-rent-in-adambakkam-chennai |
| Velachery | 1 BHK | 15000 | - | 15000 | 50000 | Not stated | Semi Furnished | 450 | 0 | https://housing.com/rent/21502736-450-sqft-1-bhk-independent-house-on-rent-in-velachery-chennai |
| Velachery | 1 RK | 15000 | - | 15000 | 50000 | Bachelor / Company | Fully Furnished | 190 | 4 | https://housing.com/rent/21609012-180-sqft-1-rk-studio-on-rent-in-velachery-chennai |
| Velachery | 1 RK | 15000 | - | 15000 | 10000 | Not stated | Fully Furnished | 400 | 0 | https://housing.com/rent/21689194-400-sqft-1-rk-independent-house-on-rent-in-velachery-chennai |
| Velachery | 2 BHK | 15000 | - | 15000 | 15000 | Not stated | Unfurnished | 650 | 0 | https://housing.com/rent/21705425-650-sqft-2-bhk-independent-house-on-rent-in-velachery-chennai |

## Leads missing deposit

| Locality | BHK | Rent | Maint | Total | Tenant | Furnishing | Sqft | Photos | Note | URL |
| --- | --- | ---: | ---: | ---: | --- | --- | ---: | ---: | --- | --- |
| Velachery | 1 BHK | 5000 | - | 5000 | Not stated | Unfurnished | 200 | 0 | Housing.com Security='None' (owner left deposit field blank/0) | https://housing.com/rent/18651016-200-sqft-1-bhk-independent-house-on-rent-in-velachery-chennai-v2 |
| Velachery | 2 BHK | 5400 | - | 5400 | Not stated | Unfurnished | 150 | 0 | Housing.com Security='None' (owner left deposit field blank/0) | https://housing.com/rent/21655429-150-sqft-2-bhk-independent-house-on-rent-in-velachery-chennai |
| Velachery | 1 BHK | 6000 | - | 6000 | Not stated | Unfurnished | 150 | 0 | Housing.com Security='None' (owner left deposit field blank/0) | https://housing.com/rent/21718545-150-sqft-1-bhk-independent-house-on-rent-in-velachery-chennai |
| Velachery | 1 RK | 7000 | - | 7000 | Not stated | Unfurnished | 1503 | 0 | Housing.com Security='None' (owner left deposit field blank/0) | https://housing.com/rent/21735312-1503-sqft-1-rk-apartment-on-rent-in-velachery-chennai |
| Velachery | 1 RK | 10000 | - | 10000 | Not stated | Unfurnished | 540 | 0 | - | https://housing.com/rent/18991092-540-sqft-1-rk-duplex-on-rent-in-velachery-chennai-v2 |
| Guindy | 2 BHK | 15000 | - | 15000 | Not stated | Unfurnished | 900 | 0 | Housing.com Security='None' (owner left deposit field blank/0) | https://housing.com/rent/21652584-900-sqft-2-bhk-independent-house-on-rent-in-guindy-chennai |
| Velachery | 1 BHK | 15000 | - | 15000 | Not stated | Semi Furnished | 950 | 0 | Housing.com Security='None' (owner left deposit field blank/0) | https://housing.com/rent/21691022-950-sqft-1-bhk-independent-house-on-rent-in-velachery-chennai |
