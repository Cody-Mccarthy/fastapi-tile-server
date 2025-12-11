## Using /sources to request only in-bounds tiles (Mapbox GL JS)

This guide explains how to use the backend `/sources` endpoint to configure your map so it only requests tiles within each dataset’s geographic extent and valid zoom range.

### 1) Discover available sources

Endpoint: `GET /sources`

Returns an array of sources. Each item includes:
- `id` (string)
- `minzoom` (number)
- `maxzoom` (number)
- `bounds` ([minLng, minLat, maxLng, maxLat]) and/or `center` ([lng, lat, zoom])

Example:
```json
[
  {
    "id": "ranch_34",
    "name": "Ranch 34",
    "format": "tms",
    "minzoom": 10,
    "maxzoom": 23,
    "bounds": [-120.42378706178701, 34.75620397954573, -120.41576255607912, 34.76368202286601],
    "center": [-120.41977480893306, 34.75994300120587, 16]
  }
]
```

### 2) Configure Mapbox GL JS to stay in-bounds

We expose both XYZ and TMS endpoints for each source:
- Multi-source XYZ (recommended): `/xyz/{id}/{z}/{x}/{y}.png`
- Multi-source TMS (direct): `/tiles/{id}/{z}/{x}/{y}.png`
- Default source shortcut: `/tiles/{z}/{x}/{y}.png` (requires DEFAULT_SOURCE_ID env var)

Recommended configuration (multi-source XYZ):
```js
const TILE_HOST = "https://tiles.codymc.net";

async function loadSources() {
  const res = await fetch(`${TILE_HOST}/sources`);
  if (!res.ok) throw new Error('Failed to load sources');
  return res.json();
}

function configureRasterSource(map, src) {
  // src.bounds: [minLng, minLat, maxLng, maxLat]
  // src.minzoom / src.maxzoom: numbers
  const tilesUrl = `${TILE_HOST}/xyz/${src.id}/{z}/{x}/{y}.png`;

  map.addSource('rasterTiles', {
    type: 'raster',
    tiles: [tilesUrl],
    tileSize: 256,
    // XYZ scheme is default; no need to set `scheme`
    minzoom: src.minzoom ?? 0,
    maxzoom: src.maxzoom ?? 24,
    bounds: src.bounds // critical: stops out‑of‑bounds tile requests
  });

  map.addLayer({ id: 'rasterLayer', type: 'raster', source: 'rasterTiles' });

  // Zoom to data
  if (Array.isArray(src.bounds) && src.bounds.length === 4) {
    map.fitBounds([[src.bounds[0], src.bounds[1]], [src.bounds[2], src.bounds[3]]], { padding: 40 });
  } else if (Array.isArray(src.center) && src.center.length === 3) {
    map.setCenter([src.center[0], src.center[1]]);
    map.setZoom(src.center[2]);
  }
}

async function initMap(map) {
  const sources = await loadSources();
  // pick a source (e.g., first or via UI)
  const src = sources.find(s => s.id === 'ranch_34') || sources[0];
  configureRasterSource(map, src);
}
```

Notes:
- Setting `bounds` ensures Mapbox does not request tiles outside your dataset (prevents 404s and wasted requests).
- Use `minzoom`/`maxzoom` from `/sources` so the client requests only levels you actually generated.
- When using `/xyz/` endpoint: DO NOT set `scheme` property (use default XYZ)
- When using `/tiles/` endpoint: MUST set `scheme: 'tms'`
- If you need to switch datasets at runtime, remove the old source/layer, then add a new one with the new `{id}` and the new `bounds`/`minzoom`/`maxzoom`.

### 3) Quick tests

- List sources:
```bash
curl -s https://tiles.codymc.net/sources | jq .
```

- Fetch a tile in XYZ (multi-source):
```bash
curl -I https://tiles.codymc.net/xyz/ranch_34/20/173538/416194.png
```

If you see 404s at low/high zoom, you may be outside `minzoom`/`maxzoom` or requesting outside `bounds`.

### 4) Common pitfalls

- Requesting outside bounds: Configure `bounds` from `/sources` in your Mapbox source.
- Wrong coordinate scheme: 
  - `/xyz/` endpoint → DO NOT set `scheme` (use default XYZ)
  - `/tiles/` endpoint → MUST set `scheme: 'tms'`
- Inverted or missing imagery: Double-check that your `scheme` matches your endpoint choice.
- Caching while iterating: Append a version query (e.g., `?v=9`) to force refresh, or purge your CDN.
- 404s: Use `/sources/{id}/tiles/{z}/{x}/{y}/exists` to debug specific tile requests.


