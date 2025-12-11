## Frontend Usage Guide (Mapbox GL JS, Next.js 14)

This document shows exactly how to consume the tile server without 404s and with complete coverage for a selected dataset.

### Endpoints (summary)
- List sources: `GET /sources`
- Source details: `GET /sources/{id}`
- Precise bounds: `GET /sources/{id}/bounds`
- Tile grid for a zoom: `GET /sources/{id}/tiles/grid?z={zoom}`
- Tile existence (XYZ): `GET /sources/{id}/tiles/{z}/{x}/{y}/exists`
- List tiles at zoom: `GET /sources/{id}/tiles/list?z={zoom}&scheme=xyz`
- Tiles (XYZ, recommended): `/xyz/{id}/{z}/{x}/{y}.png`
- Tiles (TMS, direct): `/tiles/{id}/{z}/{x}/{y}.png`

Notes:
- Tiles on disk are TMS; the `/xyz/` endpoint converts for you.
- When using `/xyz/` endpoint: Use default Mapbox XYZ scheme (no `scheme` property)
- When using `/tiles/` endpoint: Set `scheme: 'tms'` in Mapbox source config
- Use `bounds`, `minzoom`, `maxzoom` from `/sources` to avoid out-of-bounds requests.

### 1) Pick a source and configure Mapbox

```ts
const HOST = 'https://tiles.codymc.net';

type Source = {
  id: string;
  name?: string;
  minzoom?: number;
  maxzoom?: number;
  bounds?: [number, number, number, number];
  center?: [number, number, number];
};

async function fetchSources(): Promise<Source[]> {
  const res = await fetch(`${HOST}/sources`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to load sources');
  return res.json();
}

async function configureTiles(map: mapboxgl.Map, sourceId: string) {
  const srcRes = await fetch(`${HOST}/sources/${sourceId}`, { cache: 'no-store' });
  if (!srcRes.ok) throw new Error('Source not found');
  const src: Source = await srcRes.json();

  const tilesUrl = `${HOST}/xyz/${src.id}/{z}/{x}/{y}.png`;

  map.addSource('raster-src', {
    type: 'raster',
    tiles: [tilesUrl],
    tileSize: 256,
    // Use default XYZ scheme (no scheme property) when using /xyz/ endpoint
    minzoom: src.minzoom ?? 0,
    maxzoom: src.maxzoom ?? 24,
    bounds: src.bounds, // Prevents out-of-bounds tile requests
  } as any);

  map.addLayer({ id: 'raster-layer', type: 'raster', source: 'raster-src' });

  if (src.bounds) {
    map.fitBounds([[src.bounds[0], src.bounds[1]], [src.bounds[2], src.bounds[3]]], { padding: 20 });
  } else if (src.center) {
    map.setCenter([src.center[0], src.center[1]]);
    map.setZoom(src.center[2]);
  }
}
```

### 2) Prevent out‑of‑bounds requests with exact grids (optional)

If you want the exact tile span that exists at the current zoom, ask the grid and clamp your own requests:

```ts
type TileGrid = { minX: number; maxX: number; minY: number; maxY: number };

async function fetchTileGrid(sourceId: string, z: number): Promise<TileGrid> {
  const res = await fetch(`${HOST}/sources/${sourceId}/tiles/grid?z=${z}`);
  if (!res.ok) throw new Error('No grid for zoom');
  const data = await res.json();
  return data.tileGrid as TileGrid;
}
```

Mapbox itself will respect `bounds`, but the grid can be useful if you prefetch or validate URLs before hitting the server.

### 3) Debug a specific tile

```ts
async function tileExists(sourceId: string, z: number, x: number, y: number) {
  const res = await fetch(`${HOST}/sources/${sourceId}/tiles/${z}/${x}/${y}/exists`);
  return res.json();
}
```

Returns whether the XYZ tile is available and the on-disk TMS path used by the server.

### 4) Coordinate scheme

**XYZ endpoint (recommended):**
- Endpoint: `/xyz/{source_id}/{z}/{x}/{y}.png`
- Client coordinate system: XYZ (top-left origin)
- Server converts: XYZ → TMS internally
- Mapbox config: Use default XYZ scheme (no `scheme` property)

**TMS endpoint (direct):**
- Endpoint: `/tiles/{source_id}/{z}/{x}/{y}.png`
- Client coordinate system: TMS (bottom-left origin)
- Server: Direct TMS access, no conversion
- Mapbox config: Must set `scheme: 'tms'`

### 5) Zero-404 checklist

- Use `/sources` to set `bounds`, `minzoom`, `maxzoom`.
- Use `/xyz/{id}/{z}/{x}/{y}.png` for all requests.
- During testing, add a version query (e.g., `?v=9`) or purge CDN.
- If you still hit 404s, call `/sources/{id}/tiles/{z}/{x}/{y}/exists` to inspect availability.


