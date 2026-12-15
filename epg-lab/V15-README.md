# V15 — bulk registry import and scoped private guide
Upload the seven patch files to epg-lab. No workflow changes.

`python station_import.py reviewed-markets.csv` merges an explicit market,zone,call_sign,source CSV into market-registry.csv, deduplicates and validates before replacing it. No nationwide market dataset is bundled. FCC LMS public station data: https://catalog.data.gov/dataset/lms-public-database-files ; station identity/city is not proof of market membership. A suitable nationwide market assignment export remains required. Do not invent assignments or use city as DMA.

`python aggregate.py --private-guide private-guide-v15.html --guide-market "Salt Lake City"` creates a private guide excluding local-classified feeds outside the selected registry market. Nonlocal/unverified candidates remain; this is not a verified provider lineup. Omitting --guide-market retains the full guide. Collection still fetches all enabled sources. Do not publish generated schedules. No production changes or paid dependencies.

The stale BUZZR test expectation is corrected from eight to nine reviewed source variants, matching V12 behavior. No consolidation algorithm changes.
