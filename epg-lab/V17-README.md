# V17 private external delivery
Run from epg-lab:

    python aggregate.py --private-delivery private-v17 --guide-market "Salt Lake City" --guide-provider plex --guide-provider pluto
    python -m http.server 8765 --bind 127.0.0.1 --directory private-v17

Open http://127.0.0.1:8765/ in a browser. Stop with Ctrl+C. Do not commit private-v17 or its contents. The default workflow is unchanged. The report contains deliveryMetrics, not program titles. Each directory represents one fixed scope; metadata, original rows and consolidated rows are separate immutable JSON files. Manifest is atomically replaced after writing files; previous snapshot is retained and browser checks hashes before rendering. Six-hour freshness marker is provisional, not a guarantee of coverage. Empty snapshots and loss of previously successful sources are rejected; partial degradation within a successful source is not yet gated. Old files are retained locally; production cleanup, provider-independent shards, HTTP compression and cache policy remain future work. Local server does not simulate Cloudflare bandwidth. No source publication is authorized by this test.
