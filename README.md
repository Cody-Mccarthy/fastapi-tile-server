## Basic GDAL Tile Server (FastAPI + Docker)

This minimal setup builds raster tiles from the GeoTIFF in `data/` using `gdal2tiles.py` at Docker build time, then serves them via a tiny FastAPI app.

### Prerequisites
- Docker (and optionally Docker Compose)

### Build and Run (Docker)

```bash
# From the project root (where the Dockerfile is):
docker build -t tile-server --build-arg TILE_ZOOM=0-4 .
docker run --rm -p 8000:8000 tile-server
```

### Build and Run (Docker Compose)

```bash
docker compose up --build
```

### Configure Zoom Levels

Tiles are generated at build time using the `TILE_ZOOM` build arg. Example values:
- `0-3` (very small set)
- `0-4` (default in `docker-compose.yml`)
- `2-6` (larger set; longer build)

```bash
docker build -t tile-server --build-arg TILE_ZOOM=2-6 .
```

### Endpoints

**Server root:**
- Health check: `http://localhost:8000/`

**Multi-source support:**
- List sources: `GET http://localhost:8000/sources`
- Source metadata: `GET http://localhost:8000/sources/{source_id}`
- Tiles (XYZ): `http://localhost:8000/xyz/{source_id}/{z}/{x}/{y}.png`
- Tiles (TMS): `http://localhost:8000/tiles/{source_id}/{z}/{x}/{y}.png`

**Single-source (legacy, requires DEFAULT_SOURCE_ID):**
- Tiles: `http://localhost:8000/tiles/{z}/{x}/{y}.png`

### Tile Generation

Tiles are generated during Docker build using `gdal2tiles.py`:

```bash
gdal2tiles.py -z ${TILE_ZOOM} -w none /data/ranch_34.tif /tiles
```

For multi-source deployments, organize tilesets under `/tilesets/{source_id}/tiles/` and include a `metadata.json` file with bounds and zoom information.

If you change source rasters, rebuild the image to regenerate tiles.


