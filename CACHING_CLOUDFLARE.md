## Backend Tile Server: Caching, CORS, and Cloudflare

Goal: Make raster tiles load fast and stay cached (browser + Cloudflare edge), while keeping CORS permissive for web apps.

### TL;DR changes
- Keep Cloudflare Tunnel as-is (no changes needed for caching).
- Add long-lived cache headers on `/tiles/*` and `/xyz/*` at the origin (FastAPI).
- In Cloudflare, create Cache Rules for `tiles.codymc.net/tiles/*` and `tiles.codymc.net/xyz/*` to respect origin headers (or set a TTL explicitly).

---

### FastAPI origin config

We set permissive CORS. Middleware adds cache headers to responses under `/tiles/` and `/xyz/` so browsers and Cloudflare can cache aggressively.

- Cache-Control: `public, max-age=31536000, immutable`
- Accept-Ranges: `bytes`
- Access-Control-Allow-Origin: `*` (already via CORSMiddleware)

Verify headers:

```bash
# XYZ endpoint (recommended)
curl -I https://tiles.codymc.net/xyz/ranch_34/20/173528/416194.png

# TMS endpoint (direct)
curl -I https://tiles.codymc.net/tiles/ranch_34/20/173528/632371.png

# Expect: Cache-Control: public, max-age=31536000, immutable
#         Access-Control-Allow-Origin: *
#         Content-Type: image/png
```

Notes:
- PNGs are already compressed; do not recompress at the origin.
- When regenerating tiles, use query parameters (e.g., `?v=9`) or versioned paths to bypass cache.

---

### Cloudflare settings (with Tunnel)
Tunnel doesn't change caching behavior; caching is controlled at the DNS zone (edge). In the Cloudflare dashboard for `tiles.codymc.net`:

1) Create Cache Rules (Rules → Cache Rules)

**Rule 1: XYZ tiles**
- If: Host equals `tiles.codymc.net` AND URL path matches `/xyz/*`
- Then:
  - Eligible for cache: On
  - Origin Cache Control: On (preferred if you set `Cache-Control` above)
  - Browser Cache TTL: Respect origin
  - (Optional) Edge TTL override: 30d–1y if you can't set origin headers

**Rule 2: TMS tiles**
- If: Host equals `tiles.codymc.net` AND URL path matches `/tiles/*`
- Then: (same settings as above)

2) Performance options (optional)
- Enable Tiered Cache.
- Enable Brotli (PNG is not recompressed; safe to keep On).

3) Invalidation strategy
- Best practice: Use query parameters when tiles change (e.g., `?v=9`)
- Alternative: Version the tile path (e.g., `/v2/tiles/{z}/{x}/{y}.png`)
- Last resort: Use Cloudflare "Purge by prefix" for `/tiles/` and `/xyz/` if you cannot version URLs.

---

### Client expectations
- Mapbox GL JS configuration depends on endpoint choice:
  - `/xyz/{source_id}/{z}/{x}/{y}.png`: Use default XYZ scheme (no `scheme` property)
  - `/tiles/{source_id}/{z}/{x}/{y}.png`: Set `scheme: 'tms'`
- Keep a single Mapbox map instance to preserve in-memory tile cache.
- To ensure cache hits, keep the tile URL stable (same query params across requests).
- When tiles are regenerated, increment version query parameter (e.g., `?v=9` → `?v=10`).

---

### Troubleshooting
- Overlay blank? 
  - Use `/sources/{source_id}` to get bounds and zoom range
  - Confirm view is within generated zoom bounds
  - Check template includes source_id: `/xyz/{source_id}/{z}/{x}/{y}.png`
- 404s on tiles: 
  - Use `/sources/{source_id}/tiles/{z}/{x}/{y}/exists` to debug
  - Inspect `/tilesets/{source_id}/tiles/` directory structure
  - Verify `bounds`, `minzoom`, `maxzoom` are set in Mapbox source config
- CORS errors: CORSMiddleware is set to `*`. If you need to restrict later, scope `allow_origins` to known hosts.
- Inverted imagery: Check coordinate scheme matches endpoint (XYZ endpoint = default scheme, TMS endpoint = `scheme: 'tms'`).


