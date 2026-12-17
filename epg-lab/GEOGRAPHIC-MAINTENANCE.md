# Geographic maintenance (V27 staging)

The EPG refresh remains independent of geography. The annual October audit and manual workflow validate Census files and produce a review artifact; they do not deploy or overwrite a working registry. Only five explicit pilot ZIP examples are included. No third-party DMA dataset is redistributed. Automatic GPS/IP market resolution is deferred until a reliable reusable crosswalk exists. Choose a pilot market or enter a supported ZIP; national and streaming feeds remain available without a market.

## Run a check now

1. In the lab repository open Actions > Geographic maintenance audit > Run workflow (main).
2. Optionally enter the Gazetteer year. Leave blank for the current UTC year.
3. Download the geographic-review artifact. Inspect geographic-audit.json, including hashes and historical county identifiers. A failed audit does not affect the EPG.

## Manual source replacement

Download the national counties archive from https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html and the national ZCTA/county relationship file from https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt . Upload as epg-lab/geographic-inputs/counties.zip and epg-lab/geographic-inputs/zcta-county.txt respectively. Run the audit again. Remove these overrides to resume automatic downloads. The relationship URL is pinned to 2020; check the Census release page annually and update the workflow URL and parser if a new schema appears. Gazetteer and relationship years need not agree; discrepancies are reported, not silently remapped.

## Market and station updates

Only use sources with established reuse permission. Add reviewed station assignments to epg-lab/market-registry.csv (market,zone,call_sign,source). For a reviewed county crosswalk, provide epg-lab/geographic-inputs/reviewed-county-markets.csv (county_fips,market,source). Run the audit, inspect location-registry.candidate.json, and only after review replace epg-lab/location-registry.json. Preserve existing verified pilot mappings where appropriate. Never upload the unlicensed candidate DMA file. Check station sources monthly and market sources quarterly; no approved automated upstream for these is configured yet. New market names change delivery scope and require a separately planned snapshot migration; do not bypass the scope guard.

## Recovery and schedule

Revert the registry commit if a mapping is wrong. Run EPG real programming staging to publish the corrected registry. The previous snapshot remains available under existing publication rules. Change the cron in .github/workflows/geographic-maintenance.yml to adjust audit frequency. The workflow has read-only repository access and no Cloudflare credentials. No paid services are required.
