## Frontend Changes and Multi‑Source Tile Server Proposal

This document explains the frontend changes required now, and a proposal to support multiple TIFF sources with metadata (bounds) discoverability for a "zoom to image" UX.

### Current Multi-Source Implementation

The tile server now supports multiple sources with full metadata discovery.

**Tile URLs:**
- Local: `http://localhost:8000/xyz/{source_id}/{z}/{x}/{y}.png`
- Production: `https://tiles.codymc.net/xyz/{source_id}/{z}/{x}/{y}.png`

**Mapbox GL JS raster source (using XYZ endpoint):**
```js
{
  type: 'raster',
  tiles: ['https://tiles.codymc.net/xyz/ranch_34/{z}/{x}/{y}.png?v=8'],
  tileSize: 256,
  // Use default XYZ scheme - no scheme property needed
  minzoom: 10,
  maxzoom: 23,
  bounds: [-118.50, 33.80, -118.10, 34.10] // From /sources endpoint
}
```

**Layer:**
```js
{ id: 'raster', type: 'raster', source: 'ranchTiles' }
```

**Cache:** Server sends `Cache-Control: public, max-age=31536000, immutable`. Use `?v=...` when tiles change or purge Cloudflare cache.

---

### Multi-Source Features
Goal: Host multiple TIFFs, each with its own tiles and metadata (WGS84 bounds, zoom range, optional name/date). The frontend can list sources and zoom to a selected image.

#### Directory layout (host)
- Store sources under `tilesets/<id>/` containing prebuilt tiles and metadata.json:
```
/home/tric/backend/tile_server/tilesets/
  ranch_34/
    tiles/10/.../...
    tilemapresource.xml
    metadata.json
  field_7/
    tiles/10/.../...
    tilemapresource.xml
    metadata.json
```
- Serve tiles at `/tiles/<id>/{z}/{x}/{y}.png`
- Example metadata.json per source:
```json
{
  "id": "ranch_34",
  "name": "Ranch 34 (Sept 2025)",
  "format": "tms",
  "minzoom": 10,
  "maxzoom": 23,
  "bounds": [-118.50, 33.80, -118.10, 34.10],
  "center": [-118.30, 33.95, 18]  
}
```

#### Backend API (Implemented)
- GET `/sources` → array of metadata for all sources
- GET `/sources/{id}` → metadata for one source
- GET `/sources/{id}/bounds` → precise bounds and zoom range
- GET `/sources/{id}/tiles/grid?z={zoom}` → XYZ tile grid for zoom level
- GET `/sources/{id}/tiles/{z}/{x}/{y}/exists` → check tile existence
- GET `/sources/{id}/tiles/list?z={zoom}&scheme=xyz` → list all tiles at zoom
- Tiles (XYZ): `/xyz/{id}/{z}/{x}/{y}.png` (recommended)
- Tiles (TMS): `/tiles/{id}/{z}/{x}/{y}.png` (direct TMS)
- CORS + Cache headers unchanged.

Example responses:
```json
// GET /sources
[
  {
    "id": "ranch_34",
    "name": "Ranch 34 (Sept 2025)",
    "format": "tms",
    "minzoom": 10,
    "maxzoom": 23,
    "bounds": [-118.50, 33.80, -118.10, 34.10],
    "center": [-118.30, 33.95, 18]
  },
  { "id": "field_7", "name": "Field 7 (Oct 2025)", "format": "tms", "minzoom": 12, "maxzoom": 22, "bounds": [...], "center": [...] }
]
```

#### Frontend usage for multi-source
- Fetch list, populate a selector, zoom to bounds when a source is chosen.
```js
async function loadSources() {
  const res = await fetch('https://tiles.codymc.net/sources');
  return res.json();
}

function zoomToBounds(map, [minLng, minLat, maxLng, maxLat]) {
  map.fitBounds([[minLng, minLat], [maxLng, maxLat]], { padding: 40, maxZoom: 21 });
}

// When user selects a source
const src = sources.find(s => s.id === selectedId);
zoomToBounds(map, src.bounds);

// Add or update raster source with XYZ endpoint
map.addSource('rasterTiles', {
  type: 'raster',
  tiles: [`https://tiles.codymc.net/xyz/${src.id}/{z}/{x}/{y}.png?v=8`],
  tileSize: 256,
  // Use default XYZ scheme
  minzoom: src.minzoom,
  maxzoom: src.maxzoom,
  bounds: src.bounds
});
```

---

### Implementation notes (backend) - COMPLETED

Multi-source support is fully implemented in `app/main.py`:

- `TILESETS_ROOT` environment variable (default: `/tilesets`)
- Tile serving:
  - `/xyz/{source_id}/{z}/{x}/{y}.png` - XYZ endpoint with automatic coordinate conversion
  - `/tiles/{source_id}/{z}/{x}/{y}.png` - Direct TMS endpoint
- Metadata endpoints:
  - `/sources` and `/sources/{id}` read `metadata.json` from each source folder
  - Server infers bounds from `tilemapresource.xml` if not in metadata.json
  - Server infers zoom range by scanning tile directories
- CORS and cache headers are sent for all tile endpoints
- Backward compatibility:
  - `/tiles/{z}/{x}/{y}.png` works when `DEFAULT_SOURCE_ID` is set

Metadata structure:
```json
{
  "id": "source_name",
  "name": "Display Name",
  "format": "tms",
  "minzoom": 10,
  "maxzoom": 23,
  "bounds": [minLng, minLat, maxLng, maxLat],
  "center": [lng, lat, zoom]
}
```

---

### Optional enhancements
- Support XYZ tiles by adding a `format: "xyz"` in metadata and using `--xyz` at generation time; frontend can set `scheme` accordingly.
- Optional JPEG tiles for aerial imagery to reduce size (`--tile-format=jpeg --jpeg-quality=85`). Include `contentType` in metadata if mixed.
- Signed URLs or basic auth if you need to restrict access later.
