## Listing all tiles for a source and zoom (no 404s)

Use this API to fetch the complete list of available tiles for a dataset at a specific zoom level, then request only those URLs.

### Endpoint

```
GET /sources/{id}/tiles/list?z={zoom}&scheme=xyz
```

Params:
- `z` (required): zoom level to list.
- `scheme` (optional): `xyz` (default) or `tms`. When `xyz`, the response y indices are XYZ-ready and URLs point to `/xyz/{id}/...`.

### Response

```json
{
  "sourceId": "2025-S-Betteravia-34",
  "zoom": 19,
  "scheme": "xyz",
  "count": 1234,
  "tiles": [
    { "z": 19, "x": 86765, "y": 208098, "url": "/xyz/2025-S-Betteravia-34/19/86765/208098.png" },
    { "z": 19, "x": 86766, "y": 208095, "url": "/xyz/2025-S-Betteravia-34/19/86766/208095.png" }
  ]
}
```

### Usage with Mapbox GL JS

```ts
async function loadAllTilesForZoom(sourceId: string, zoom: number) {
  const res = await fetch(`https://tiles.codymc.net/sources/${sourceId}/tiles/list?z=${zoom}&scheme=xyz`);
  if (!res.ok) throw new Error('Failed to list tiles');
  const data = await res.json();
  return data.tiles as { z: number; x: number; y: number; url: string }[];
}

// Example: prefetch or render markers for each returned tile URL
```

### Notes
- The list reflects exactly what exists on disk; requesting only these URLs will avoid 404s.
- Combine this with `/sources/{id}` or `/sources/{id}/bounds` to set `bounds`, `minzoom`, and `maxzoom` on your map source.
- When using the returned URLs (which point to `/xyz/`), use default XYZ scheme in Mapbox (no `scheme` property).
- The `scheme` parameter in the API request controls the URL format in the response:
  - `scheme=xyz` (default): Returns `/xyz/` URLs with XYZ y-coordinates
  - `scheme=tms`: Returns `/tiles/` URLs with TMS y-coordinates















