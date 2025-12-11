## Frontend Guide: Using the Tile Server

This document summarizes what changed in the backend and how to consume tiles from web apps.

### Endpoints
- Local dev: `http://localhost:8090/tiles/{z}/{x}/{y}.png`
- Via Cloudflare tunnel: `https://tiles.codymc.net/tiles/{z}/{x}/{y}.png`

### Tiling scheme and zooms
- Scheme: TMS (origin bottom-left). Use `scheme: 'tms'` in Mapbox GL JS.
- Current zoom coverage on server: 16–23 (we can extend if needed).

### CORS and caching
- CORS: permissive (`*`) from the backend so web apps can fetch tiles.
- Cache headers on tiles:
  - `Cache-Control: public, max-age=31536000, immutable`
  - `Accept-Ranges: bytes`
  - `Content-Type: image/png`
- Cloudflare: add a Cache Rule to respect origin Cache-Control for `tiles.codymc.net/tiles/*`.

### Mapbox GL JS minimal example

```html
<!doctype html>
<html>
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Tile Server Demo</title>
    <link href="https://api.mapbox.com/mapbox-gl-js/v2.15.0/mapbox-gl.css" rel="stylesheet" />
    <style>
      html, body { height: 100%; margin: 0; }
      #map { width: 100%; height: 100%; }
    </style>
  </head>
  <body>
    <div id="map"></div>
    <script src="https://api.mapbox.com/mapbox-gl-js/v2.15.0/mapbox-gl.js"></script>
    <script>
      mapboxgl.accessToken = "YOUR_MAPBOX_ACCESS_TOKEN";
      const map = new mapboxgl.Map({
        container: 'map',
        style: {
          version: 8,
          sources: {
            ranchTiles: {
              type: 'raster',
              tiles: [
                // 'http://localhost:8090/tiles/{z}/{x}/{y}.png',
                'https://tiles.codymc.net/tiles/{z}/{x}/{y}.png'
              ],
              tileSize: 256,
              scheme: 'tms',
              minzoom: 16,
              maxzoom: 23
            }
          },
          layers: [
            { id: 'ranch-layer', type: 'raster', source: 'ranchTiles', paint: { 'raster-opacity': 1 } }
          ]
        },
        // Adjust center/zoom for your area
        center: [-118.25, 34.05],
        zoom: 16,
        minZoom: 16,
        maxZoom: 23
      });
    </script>
  </body>
  </html>
```

### Tips
- If you regenerate tiles, prefer versioned paths (e.g. `/v2/tiles/...`) or add a cache-buster query param during testing (e.g., `?v=3`).
- 404s usually mean you panned outside the raster or requested a zoom we didn’t generate.
- Keep one map instance to benefit from in-memory tile cache.


