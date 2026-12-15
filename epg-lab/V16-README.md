# V16 private provider scope
Upload the six changed files to epg-lab. No workflow changes.

`python aggregate.py --private-guide private-guide-v16.html --guide-market "Salt Lake City" --guide-provider plex --guide-provider pluto`

Repeat --guide-provider for each service. --observed-only restricts to the small manually observed provider/name list; --include-unknown explicitly includes feeds without provider evidence (not verified availability). Without provider flags the previous scope is retained. Provider labels are candidates, not subscriptions or verified regional availability. YouTube TV and Prime have no feed associations in this revision. The local guide remembers view, market, scope and provider filter when browser local storage is available. No network transmission of preferences. Existing reviewed channel links are retained; no new links inferred. Report providerScope shows before/after counts; compare gzipBytes with V15. Keep generated HTML private. The provider filter is applied before consolidation, preserving selected feed variants. The browser dropdown is a display filter, not a new data download. No production deployment.
