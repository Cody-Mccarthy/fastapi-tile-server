### Tile Server API

This document describes the HTTP API exposed by the FastAPI tile server in `app/main.py`. It covers how to list available sources and how to fetch tiles.

- **Base URL (local dev)**: `http://localhost:8000`
- **Auth**: None
- **CORS**: Allowed for all origins
- **Caching**: Tiles under `/tiles/` and `/xyz/` include `Cache-Control: public, max-age=31536000, immutable`

---

### Concepts

- **Source**: A dataset available under the tilesets root, identified by an `id` (directory name). Each source typically contains a `tiles/` directory with TMS tiles and may include an optional `metadata.json`.
- **Schemes**:
  - **TMS**: Origin bottom-left (on-disk layout from `gdal2tiles.py`). Server path: `/tiles/{source_id}/{z}/{x}/{y}.png`.
  - **XYZ**: Origin top-left (common in web maps). Server path: `/xyz/{source_id}/{z}/{x}/{y}.png`.

Environment variables:
- **TILESETS_ROOT**: Filesystem root containing sources. Default: `/tilesets`
- **DEFAULT_SOURCE_ID**: If set, enables shorthand tiles at `/tiles/{z}/{x}/{y}.png` for that default source.

---

### Source metadata endpoints

- **GET `/sources`** — List all sources

  Returns array of source objects:

  ```json
  [
    {
      "id": "my_source",
      "name": "My Source",
      "format": "tms",
      "minzoom": 10,
      "maxzoom": 22,
      "bounds": [-118.5, 33.8, -118.1, 34.1],
      "center": [-118.3, 33.95, 18]
    }
  ]
  ```

- **GET `/sources/{source_id}`** — Get one source

  Returns the same shape as items from `/sources`. `404` if not found.

- **GET `/sources/{source_id}/bounds`** — Precise bounds and zooms

  ```json
  {
    "sourceId": "my_source",
    "preciseBounds": { "west": -118.5, "south": 33.8, "east": -118.1, "north": 34.1 },
    "minzoom": 10,
    "maxzoom": 22
  }
  ```

- **GET `/sources/{source_id}/tiles/grid?z={zoom}`** — Inclusive XYZ tile grid at a zoom

  Useful to know the rectangular range of XYZ indices that intersect the source bounds.

  ```json
  {
    "sourceId": "my_source",
    "zoom": 19,
    "tileGrid": { "minX": 86760, "maxX": 86780, "minY": 208090, "maxY": 208110 }
  }
  ```

- **GET `/sources/{source_id}/tiles/{z}/{x}/{y}/exists`** — Check if a single XYZ tile exists

  Converts XYZ to on-disk TMS and reports whether that tile file exists and whether the XYZ falls within bounds.

  ```json
  {
    "exists": true,
    "url": "/xyz/my_source/19/86765/208098.png",
    "path": "/tilesets/my_source/tiles/19/86765/12345.png",
    "within_bounds": true
  }
  ```

- **GET `/sources/{source_id}/tiles/list?z={zoom}&scheme=xyz|tms`** — List all available tiles at a zoom

  Returns every tile that exists on disk for the provided zoom. When `scheme=xyz` (default), `y` values and `url` are XYZ-ready; when `scheme=tms`, they are TMS.

  ```json
  {
    "sourceId": "my_source",
    "zoom": 19,
    "scheme": "xyz",
    "count": 1234,
    "tiles": [
      { "z": 19, "x": 86765, "y": 208098, "url": "/xyz/my_source/19/86765/208098.png" }
    ]
  }
  ```

---

### Tile endpoints

- **GET `/xyz/{source_id}/{z}/{x}/{y}.png`** — Fetch one tile (XYZ)

  The server converts the XYZ `y` to on-disk TMS and returns the PNG if present. `404` if not found.

- **GET `/tiles/{source_id}/{z}/{x}/{y}.png`** — Fetch one tile (TMS)

  Directly addresses the on-disk TMS path. `404` if not found.

- **GET `/tiles/{z}/{x}/{y}.png`** — Fetch a tile from the default source (XYZ)

  Enabled only if `DEFAULT_SOURCE_ID` is configured. `404` otherwise.

- **GET `/debug/xyz/{source_id}/{z}/{x}/{y}`** — Debug XYZ→TMS conversion

  Returns JSON showing computed `y_tms`, file `path`, `exists`, and `within_bounds`.

---

### Root endpoint

- **GET `/`**

  Health and examples:

  ```json
  {
    "message": "Tile server is running",
    "tiles_template": "/tiles/{z}/{x}/{y}.png",
    "example": "/tiles/0/0/0.png"
  }
  ```

---

### Example usage

- **List sources**

  ```bash
  curl -s "http://localhost:8000/sources" | jq
  ```

- **Get one source and fly-to on frontend**

  ```bash
  curl -s "http://localhost:8000/sources/my_source" | jq
  ```

- **List all available tiles at zoom 19 (XYZ-ready URLs)**

  ```bash
  curl -s "http://localhost:8000/sources/my_source/tiles/list?z=19&scheme=xyz" | jq
  ```

- **Fetch a single XYZ tile**

  ```bash
  curl -o 208098.png "http://localhost:8000/xyz/my_source/19/86765/208098.png"
  ```

---

### Mapbox GL JS integration

**Option 1: XYZ endpoint (Recommended)**

The `/xyz/` endpoint converts XYZ to TMS internally. Use default XYZ scheme:

```js
const rasterSource = {
  type: 'raster',
  tiles: ['http://localhost:8000/xyz/my_source/{z}/{x}/{y}.png'],
  tileSize: 256
  // Default scheme is XYZ - DO NOT set scheme: 'tms'
};
```

**Option 2: TMS endpoint (Direct)**

The `/tiles/` endpoint serves TMS tiles directly. Requires `scheme: 'tms'`:

```js
const rasterSource = {
  type: 'raster',
  tiles: ['http://localhost:8000/tiles/my_source/{z}/{x}/{y}.png'],
  tileSize: 256,
  scheme: 'tms' // Required for TMS coordinates
};
```

**Summary:**
- `/xyz/{source_id}/{z}/{x}/{y}.png` → Use default XYZ scheme (no `scheme` property)
- `/tiles/{source_id}/{z}/{x}/{y}.png` → Use `scheme: 'tms'`

---

### Field definitions

- **id**: Source identifier (directory name under `TILESETS_ROOT`).
- **bounds**: `[minLng, minLat, maxLng, maxLat]` in WGS84.
- **center**: `[lng, lat, zoom]` helpful for initial viewport. If not provided, the server may infer it from `bounds` and zoom range.
- **minzoom/maxzoom**: Numeric zoom limits. If not provided in `metadata.json`, the server infers them by scanning the `tiles/` folders.

---

### Errors

- `404` for unknown `source_id`, missing zoom folders, or non-existent tile files.
- `400` for invalid parameters (e.g., malformed `y`).

---

### Notes

- Source directories live under `TILESETS_ROOT` and must contain `tiles/` with TMS tiles. An optional `metadata.json` may include `name`, `format`, `minzoom`, `maxzoom`, `bounds`, and `center`.
- The server attempts to parse bounds from `tilemapresource.xml` when available and will infer min/max zoom by scanning the filesystem if not supplied.


