# 99acres API reverse-engineering report

Status: BLOCKED (reCAPTCHA triggered on request #5).

## Block evidence

After 4 HTTP 200 captures in an isolated `api-anything` profile, the 5th request (Adambakkam page 3) redirected to a reCAPTCHA challenge page.

- Capture id: `cmy9utdvd`
- Challenge URL: `https://www.99acres.com/load/verifycaptcha?redirectionPath=%2Fproperty-for-rent-in-adambakkam-chennai-south-ffid-page-3`
- `api-anything` flag: `blocked: "reCAPTCHA challenge page (HTTP 200)"`
- Action taken: stopped all requests to 99acres immediately.
No CAPTCHA bypass, no login, and no further HTTP or browser requests were sent.

## Reverse-engineered source

99acres serves rent search results in the HTML document itself via `window.__initialData__`.
No separate public JSON search XHR was fired on initial load or page 2/3 navigation.
The background XHRs observed were analytics (`clickStreamTracking`), fingerprinting (`POST /api-aggregator/common/d/f`), and logged-out 401 endpoints (`getshortlist`, `doStaticPageLogin`, `Beacon`).

Relevant fields inside `window.__initialData__.srp.pageData.properties`:

- Identity and text: `PROP_ID`, `SPID`, `PROP_HEADING`, `DESCRIPTION`, `CLASS_HEADING`, `SOCIETY_NAME`, `PROP_NAME`
- Rent and deposit: `MIN_PRICE`, `MAX_PRICE`, `DEPOSIT`, `DEPOSIT_TYPE` (`FIXED` or `MULTIPLE` months of rent)
- Tenant preference: `FORMATTED.TENANT_PREFERENCES` and `RENTAL_ATTRIBUTES.occ_r` (`SM` Single Men, `SW` Single Women, `FA` Family, `CL` Company Lease)
- Specs: `BEDROOM_NUM`, `BUILTUP_SQFT`, `CARPET_SQFT`, `SUPERBUILTUP_SQFT`, `FORMATTED.FURNISH_LABEL`, `AVAILABILITY`, `AVAILABILITY_DATE`, `REGISTER_DATE`
- Location and link: `LOCALITY`, `LOCALITY_WO_CITY`, `MAP_DETAILS.LATITUDE`, `MAP_DETAILS.LONGITUDE`, `PD_URL`
- Photos: `PROPERTY_IMAGES` and `MEDIUM_PHOTO_URL` on `https://imagecdn.99acres.com/media1/...`

Pagination works via path suffix `-page-N`, for example:

- `https://www.99acres.com/property-for-rent-in-velachery-chennai-south-ffid-page-2`
- `https://www.99acres.com/property-for-rent-in-velachery-chennai-south-ffid-page-3`

Query parameter `?budget_max=15000` on the SEO locality URL did not filter Velachery results (`MIN_PRICE` ranged from 20,000 to 210,000 on page 1).
HTML links showed dedicated SEO budget URLs such as `flats-for-rent-in-velachery-chennai-south-10-thousand-to-15-thousand-ffid` and `independent-house-for-rent-in-velachery-chennai-south-5-thousand-to-10-thousand-ffid`.
Those budget URLs could not be fetched before reCAPTCHA triggered.

## api-anything operation saved

- Site: `99acres`
- Op: `searchRent`
- Spec path: `C:/Users/rjaya/.api-anything/sites/99acres.json`
- Extraction: embedded regex `window\.__initialData__\s*=\s*([\[{])`, extract `srp.pageData.properties`
- Params: `path:string` (two offline examples: `cmy9usel1` page 2 and `cmy9uswn5` page 3)
- `minTier`: 1
- Warnings: 0 (no live cookies or session tokens exported)
- Live `api-anything verify 99acres`: skipped because 99acres served `/load/verifycaptcha` right after capture #4.

## Note on parallel Chrome profile lock

Running multiple `api-anything` agents against the default `~/.api-anything/profile` caused Chrome launch exitCode 21.
This run used `$env:API_ANYTHING_HOME="$env:TEMP\aa-99acres"` for isolation and exported only the clean spec JSON to `C:/Users/rjaya/.api-anything/sites/99acres.json`.

## Counts from already-captured pages

Total unique listings captured before block: 75 (Velachery pages 1 to 3 of 12; 287 total reported).
Of those 75 listings, 57 had clean `https://imagecdn.99acres.com/media1/...` property photos.
7 listings had `rent <= 15000`:

- `verified_active`: 2 (both in Velachery; 1 with 4 photos)
- `leads_missing_deposit`: 1 (Velachery; 0 photos)
- Excluded as family-only (`FA`): 4

| Locality | Status | Captured | Verified active | Missing deposit | With photos (qualified) |
| --- | --- | --- | --- | --- | --- |
| Guindy | `cmy9unato` returned 0 items with `preference=B&budget_max=15000`; retry stopped | 0 | 0 | 0 | 0 |
| Adambakkam | Attempt 1 timed out; attempt 2 hit `/load/verifycaptcha` | 0 | 0 | 0 | 0 |
| Velachery | Partial (pages 1-3 of 12, 287 reported) | 75 | 2 | 1 | 1 |
| Virugambakkam | Not attempted due to reCAPTCHA | 0 | 0 | 0 | 0 |
| Saligramam | Not attempted due to reCAPTCHA | 0 | 0 | 0 | 0 |

Earlier `a99-probe.jsonl` contained 25 page-1 text cards for Adambakkam (no URLs or photos), including 4 under 15,000, which are not included in `api-99acres.json` because they lack direct listing URLs and photo URLs.

## Qualified listings extracted

1. `S96697732` (`verified_active`) - 1 BHK House, TNHB Colony, Velachery, rent 8,000, deposit 40,000, Single Men (`SM`), unfurnished, immediate, posted 19th Dec 2026, Owner, 4 photos.
   URL: `https://www.99acres.com/1-bhk-bedroom-independent-house-villa-for-rent-in-tnhb-colony-chennai-south-600-sqft-spid-S96697732`
2. `K96933350` (`verified_active`) - 1 BHK House, Nehru Nagar, Velachery, rent 8,000, deposit 40,000, Family/Single Men/Single Women (`SW,SM,FA`), unfurnished, immediate, posted Yesterday, Owner, 0 photos.
   URL: `https://www.99acres.com/1-bhk-bedroom-independent-house-villa-for-rent-in-nehru-nagar-velachery-chennai-south-400-sqft-spid-K96933350`
3. `H96888678` (`leads_missing_deposit`) - 1 RK Studio, Baby Nagar, Velachery, rent 8,000, deposit unstated, Single Men/Single Women (`SW,SM`), semifurnished, 150 sqft, immediate, posted 27th Dec 2026, Owner, 0 photos.
   URL: `https://www.99acres.com/studio-apartment-flat-for-rent-in-baby-nagar-chennai-south-150-sqft-spid-H96888678`

## Output files

- [api-99acres.json](file:///C:/Users/rjaya/Desktop/currently-working-projects/veedu/swarm-run-2026-12-30/api-99acres.json)
- [api-99acres.md](file:///C:/Users/rjaya/Desktop/currently-working-projects/veedu/swarm-run-2026-12-30/api-99acres.md)
- [99acres.json](file:///C:/Users/rjaya/.api-anything/sites/99acres.json)
