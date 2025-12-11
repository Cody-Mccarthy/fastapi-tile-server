import json
import os
from typing import Any, Dict, List, Optional
from xml.etree import ElementTree as ET
import math
import logging

from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware


app = FastAPI(title="Basic GDAL Tile Server")
logger = logging.getLogger("tile_server")
def _log(msg: str):
    # Print to stdout so logs always appear under uvicorn
    print(msg, flush=True)

# Allow web clients to fetch tiles from other origins (e.g., tiles.codymc.net)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Configuration
TILESETS_ROOT = os.environ.get("TILESETS_ROOT", "/tilesets")
DEFAULT_SOURCE_ID = os.environ.get("DEFAULT_SOURCE_ID")


# Add cache headers for tiles so browsers/CDN can cache aggressively
@app.middleware("http")
async def add_tile_cache_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/tiles/") or request.url.path.startswith("/xyz/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        response.headers.setdefault("Access-Control-Allow-Origin", "*")
        response.headers["Accept-Ranges"] = "bytes"
    return response

# NOTE: We serve tiles via explicit routes to avoid conflicts with mounted apps


def _read_metadata_json(source_dir: str) -> Optional[Dict[str, Any]]:
    metadata_path = os.path.join(source_dir, "metadata.json")
    if os.path.isfile(metadata_path):
        try:
            with open(metadata_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None
    return None


def _read_bounds_from_tilemap(source_dir: str) -> Optional[List[float]]:
    # Parse OGC TMS tilemapresource.xml to get BoundingBox (namespace-insensitive)
    candidate_paths = [
        os.path.join(source_dir, "tilemapresource.xml"),
        os.path.join(source_dir, "tiles", "tilemapresource.xml"),
    ]
    tilemap_path = next((p for p in candidate_paths if os.path.isfile(p)), None)
    if tilemap_path is None:
        return None
    try:
        tree = ET.parse(tilemap_path)
        root = tree.getroot()
        bbox_el = None
        for el in root.iter():
            tag = el.tag.split('}')[-1] if '}' in el.tag else el.tag
            if tag.lower() == "boundingbox":
                bbox_el = el
                break
        if bbox_el is None:
            return None
        # Case-insensitive attributes
        attrs_lower = {k.lower(): v for k, v in bbox_el.attrib.items()}
        minx_s = attrs_lower.get("minx")
        miny_s = attrs_lower.get("miny")
        maxx_s = attrs_lower.get("maxx")
        maxy_s = attrs_lower.get("maxy")
        if None in (minx_s, miny_s, maxx_s, maxy_s):
            return None
        return [float(minx_s), float(miny_s), float(maxx_s), float(maxy_s)]
    except Exception:
        return None


def _infer_zoom_range(tiles_dir: str) -> (Optional[int], Optional[int]):
    if not os.path.isdir(tiles_dir):
        return None, None
    try:
        zooms = []
        for name in os.listdir(tiles_dir):
            if name.isdigit():
                zooms.append(int(name))
        if not zooms:
            return None, None
        return min(zooms), max(zooms)
    except Exception:
        return None, None


def _list_sources() -> List[Dict[str, Any]]:
    sources: List[Dict[str, Any]] = []
    if not os.path.isdir(TILESETS_ROOT):
        return sources
    for entry in os.listdir(TILESETS_ROOT):
        source_root = os.path.join(TILESETS_ROOT, entry)
        if not os.path.isdir(source_root):
            continue
        # Expect tiles under <id>/tiles
        tiles_dir = os.path.join(source_root, "tiles")
        metadata = _read_metadata_json(source_root) or {}
        bounds = metadata.get("bounds") or _read_bounds_from_tilemap(source_root)
        minzoom = metadata.get("minzoom")
        maxzoom = metadata.get("maxzoom")
        if minzoom is None or maxzoom is None:
            inferred_min, inferred_max = _infer_zoom_range(tiles_dir)
            if minzoom is None:
                minzoom = inferred_min
            if maxzoom is None:
                maxzoom = inferred_max
        center = metadata.get("center")
        if center is None and bounds and minzoom is not None and maxzoom is not None:
            minx, miny, maxx, maxy = bounds
            center_lng = (minx + maxx) / 2.0
            center_lat = (miny + maxy) / 2.0
            center_zoom = int(round((int(minzoom) + int(maxzoom)) / 2.0))
            center = [center_lng, center_lat, center_zoom]

        sources.append({
            "id": entry,
            "name": metadata.get("name", entry),
            "format": metadata.get("format", "tms"),
            "minzoom": minzoom,
            "maxzoom": maxzoom,
            "bounds": bounds,
            "center": center,
        })
    return sources


def _get_source_by_id(source_id: str) -> Optional[Dict[str, Any]]:
    target = (source_id or "").lower()
    for s in _list_sources():
        sid = s.get("id")
        if isinstance(sid, str) and sid.lower() == target:
            return s
    # Fallback: direct case-insensitive scan of TILESETS_ROOT and construct metadata
    if not os.path.isdir(TILESETS_ROOT):
        return None
    try:
        for entry in os.listdir(TILESETS_ROOT):
            if not isinstance(entry, str):
                continue
            if entry.lower() != target:
                continue
            source_root = os.path.join(TILESETS_ROOT, entry)
            if not os.path.isdir(source_root):
                continue
            tiles_dir = os.path.join(source_root, "tiles")
            metadata = _read_metadata_json(source_root) or {}
            bounds = metadata.get("bounds") or _read_bounds_from_tilemap(source_root)
            minzoom = metadata.get("minzoom")
            maxzoom = metadata.get("maxzoom")
            if minzoom is None or maxzoom is None:
                inferred_min, inferred_max = _infer_zoom_range(tiles_dir)
                if minzoom is None:
                    minzoom = inferred_min
                if maxzoom is None:
                    maxzoom = inferred_max
            center = metadata.get("center")
            if center is None and bounds and minzoom is not None and maxzoom is not None:
                minx, miny, maxx, maxy = bounds
                center_lng = (minx + maxx) / 2.0
                center_lat = (miny + maxy) / 2.0
                center_zoom = int(round((int(minzoom) + int(maxzoom)) / 2.0))
                center = [center_lng, center_lat, center_zoom]
            return {
                "id": entry,
                "name": metadata.get("name", entry),
                "format": metadata.get("format", "tms"),
                "minzoom": minzoom,
                "maxzoom": maxzoom,
                "bounds": bounds,
                "center": center,
            }
    except Exception:
        return None
    return None


def _lonlat_to_tile_xyz(lon: float, lat: float, zoom: int) -> (int, int):
    # Clamp latitude to Web Mercator limits
    lat = max(min(lat, 85.05112878), -85.05112878)
    lat_rad = math.radians(lat)
    n = 2.0 ** zoom
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return x, y


def _xyz_in_bounds(source: Dict[str, Any], z: int, x: int, y_xyz: int) -> Optional[bool]:
    bounds = source.get("bounds")
    if not bounds or len(bounds) != 4:
        return None
    min_lng, min_lat, max_lng, max_lat = bounds
    # Compute XYZ tile span at this zoom
    x_min, y_max = _lonlat_to_tile_xyz(min_lng, min_lat, z)  # south-west (note: y grows down)
    x_max, y_min = _lonlat_to_tile_xyz(max_lng, max_lat, z)  # north-east
    # Normalize ranges
    if x_min > x_max:
        x_min, x_max = x_max, x_min
    if y_min > y_max:
        y_min, y_max = y_max, y_min
    return (x_min <= x <= x_max) and (y_min <= y_xyz <= y_max)


def _xyz_tile_grid_for_zoom(source: Dict[str, Any], z: int) -> Optional[Dict[str, int]]:
    bounds = source.get("bounds")
    if not bounds or len(bounds) != 4:
        return None
    min_lng, min_lat, max_lng, max_lat = bounds
    # Compute inclusive XYZ ranges at zoom z
    x_min, y_max = _lonlat_to_tile_xyz(min_lng, min_lat, z)  # SW
    x_max, y_min = _lonlat_to_tile_xyz(max_lng, max_lat, z)  # NE
    if x_min > x_max:
        x_min, x_max = x_max, x_min
    if y_min > y_max:
        y_min, y_max = y_max, y_min
    return {"minX": x_min, "maxX": x_max, "minY": y_min, "maxY": y_max}


@app.get("/sources")
def list_sources() -> List[Dict[str, Any]]:
    sources = _list_sources()
    try:
        sample_ids = [s.get("id") for s in sources][:20]
        _log(f"List sources: root={TILESETS_ROOT} count={len(sources)} sample={sample_ids}")
    except Exception:
        pass
    return sources


@app.get("/sources/{source_id}")
def get_source(source_id: str) -> Dict[str, Any]:
    s = _get_source_by_id(source_id)
    if s:
        return s
    try:
        available = [src.get("id") for src in _list_sources()]
        _log(f"get_source 404: requested={source_id} root={TILESETS_ROOT} available={available}")
    except Exception:
        pass
    raise HTTPException(status_code=404, detail="Source not found")


@app.get("/sources/{source_id}/bounds")
def get_source_bounds(source_id: str) -> Dict[str, Any]:
    src = _get_source_by_id(source_id)
    if not src:
        raise HTTPException(status_code=404, detail="Source not found")
    bounds = src.get("bounds")
    if bounds and len(bounds) == 4:
        west, south, east, north = bounds
    else:
        west = south = east = north = None
    return {
        "sourceId": source_id,
        "preciseBounds": {"west": west, "south": south, "east": east, "north": north},
        "minzoom": src.get("minzoom"),
        "maxzoom": src.get("maxzoom"),
    }


@app.get("/sources/{source_id}/tiles/grid")
def get_source_tile_grid(source_id: str, z: int) -> Dict[str, Any]:
    src = _get_source_by_id(source_id)
    if not src:
        raise HTTPException(status_code=404, detail="Source not found")
    grid = _xyz_tile_grid_for_zoom(src, z)
    if not grid:
        raise HTTPException(status_code=400, detail="Bounds unavailable for this source")
    return {"sourceId": source_id, "zoom": z, "tileGrid": grid}


@app.get("/sources/{source_id}/tiles/{z}/{x}/{y}/exists")
def get_source_tile_exists(source_id: str, z: int, x: int, y: int) -> Dict[str, Any]:
    # XYZ input → convert to TMS on disk
    max_index = (1 << z) - 1
    y_tms = max_index - y
    src = _get_source_by_id(source_id)
    if not src:
        raise HTTPException(status_code=404, detail="Source not found")
    actual_id = src.get("id")
    tile_path = os.path.join(TILESETS_ROOT, actual_id, "tiles", str(z), str(x), f"{y_tms}.png")
    exists = os.path.isfile(tile_path)
    url = f"/xyz/{source_id}/{z}/{x}/{y}.png"
    within = _xyz_in_bounds(src, z, x, y) if src is not None else None
    return {"exists": exists, "url": url, "path": tile_path, "within_bounds": within}


@app.get("/sources/{source_id}/tiles/list")
def list_source_tiles(
    source_id: str,
    z: int = Query(..., description="Zoom level to list"),
    scheme: str = Query("xyz", regex="^(xyz|tms)$", description="Coordinate scheme for y"),
) -> Dict[str, Any]:
    src = _get_source_by_id(source_id)
    if not src:
        raise HTTPException(status_code=404, detail="Source not found")
    actual_id = src.get("id")
    z_dir = os.path.join(TILESETS_ROOT, actual_id, "tiles", str(z))
    if not os.path.isdir(z_dir):
        raise HTTPException(status_code=404, detail="Zoom not available")
    tiles: List[Dict[str, Any]] = []
    max_index = (1 << z) - 1
    try:
        for x_name in sorted(os.listdir(z_dir)):
            if not x_name.isdigit():
                continue
            x = int(x_name)
            x_dir = os.path.join(z_dir, x_name)
            if not os.path.isdir(x_dir):
                continue
            for fn in sorted(os.listdir(x_dir)):
                if not fn.endswith('.png'):
                    continue
                y_tms_str = fn[:-4]
                if not y_tms_str.isdigit():
                    continue
                y_tms = int(y_tms_str)
                y_xyz = max_index - y_tms
                if scheme == "xyz":
                    y_out = y_xyz
                    url = f"/xyz/{source_id}/{z}/{x}/{y_out}.png"
                else:
                    y_out = y_tms
                    url = f"/tiles/{source_id}/{z}/{x}/{y_out}.png"
                tiles.append({"z": z, "x": x, "y": y_out, "url": url})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to scan tiles: {e}")
    return {
        "sourceId": source_id,
        "zoom": z,
        "scheme": scheme,
        "count": len(tiles),
        "tiles": tiles,
    }


@app.get("/tiles/{source_id}/{z}/{x}/{y}.png")
def get_source_tile(source_id: str, z: int, x: int, y: str):
    # TMS route (y is TMS index on disk)
    y_name = y if y.endswith(".png") else f"{y}.png"
    src = _get_source_by_id(source_id)
    if not src:
        raise HTTPException(status_code=404, detail="Source not found")
    actual_id = src.get("id")
    tile_path = os.path.join(TILESETS_ROOT, actual_id, "tiles", str(z), str(x), y_name)
    exists = os.path.isfile(tile_path)
    # Also check bounds/zoom expectations (convert TMS->XYZ for y check)
    try:
        y_tms = int(y_name[:-4])
    except Exception:
        y_tms = None
    y_xyz = None
    within = None
    if y_tms is not None:
        max_index = (1 << z) - 1
        y_xyz = max_index - y_tms
        if src is not None:
            within = _xyz_in_bounds(src, z, x, y_xyz)
    _log(f"TMS id={source_id} z={z} x={x} y_tms={y_tms} y_xyz={y_xyz} path={tile_path} exists={exists} within_bounds={within}")
    if not exists:
        raise HTTPException(status_code=404, detail="Tile not found")
    return FileResponse(tile_path, media_type="image/png")


# Note: Legacy single-source route removed; use /tiles/{source_id}/...


# Static mount removed; use multi-source routes under /tiles/{source_id}/...


def _normalize_y_param(y: str) -> int:
    # Accept both bare number and number.png
    y_name = y
    if y_name.endswith(".png"):
        y_name = y_name[:-4]
    return int(y_name)


@app.get("/xyz/{source_id}/{z}/{x}/{y}.png")
def get_source_tile_xyz(source_id: str, z: int, x: int, y: str):
    # XYZ to TMS conversion: y_tms = (2^z - 1) - y_xyz
    try:
        y_xyz = _normalize_y_param(y)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid y")
    max_index = (1 << z) - 1
    y_tms = max_index - y_xyz
    src = _get_source_by_id(source_id)
    if not src:
        raise HTTPException(status_code=404, detail="Source not found")
    actual_id = src.get("id")
    tile_path = os.path.join(TILESETS_ROOT, actual_id, "tiles", str(z), str(x), f"{y_tms}.png")
    exists = os.path.isfile(tile_path)
    within = _xyz_in_bounds(src, z, x, y_xyz) if src is not None else None
    _log(f"XYZ id={source_id} z={z} x={x} y_xyz={y_xyz} -> y_tms={y_tms} path={tile_path} exists={exists} within_bounds={within}")
    if not exists:
        raise HTTPException(status_code=404, detail="Tile not found")
    return FileResponse(tile_path, media_type="image/png")


@app.get("/debug/xyz/{source_id}/{z}/{x}/{y}")
def debug_source_tile_xyz(source_id: str, z: int, x: int, y: str) -> Dict[str, Any]:
    try:
        y_xyz = _normalize_y_param(y)
    except Exception:
        return {"ok": False, "error": "invalid y", "y": y}
    max_index = (1 << z) - 1
    y_tms = max_index - y_xyz
    src = _get_source_by_id(source_id)
    if not src:
        return {"ok": False, "error": "source not found", "source_id": source_id}
    actual_id = src.get("id")
    tile_path = os.path.join(TILESETS_ROOT, actual_id, "tiles", str(z), str(x), f"{y_tms}.png")
    exists = os.path.isfile(tile_path)
    within = _xyz_in_bounds(src, z, x, y_xyz) if src is not None else None
    return {
        "ok": True,
        "source_id": source_id,
        "z": z,
        "x": x,
        "y_xyz": y_xyz,
        "y_tms": y_tms,
        "path": tile_path,
        "exists": exists,
        "within_bounds": within,
        "bounds": src.get("bounds") if src else None,
        "minzoom": src.get("minzoom") if src else None,
        "maxzoom": src.get("maxzoom") if src else None,
    }


@app.get("/tiles/{z}/{x}/{y}.png")
def get_default_tile_xyz(z: int, x: int, y: str):
    if not DEFAULT_SOURCE_ID:
        raise HTTPException(status_code=404, detail="Default source not configured")
    try:
        y_xyz = _normalize_y_param(y)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid y")
    max_index = (1 << z) - 1
    y_tms = max_index - y_xyz
    tile_path = os.path.join(TILESETS_ROOT, DEFAULT_SOURCE_ID, "tiles", str(z), str(x), f"{y_tms}.png")
    exists = os.path.isfile(tile_path)
    src = _get_source_by_id(DEFAULT_SOURCE_ID) if DEFAULT_SOURCE_ID else None
    within = _xyz_in_bounds(src, z, x, y_xyz) if src is not None else None
    _log(f"XYZ default z={z} x={x} y_xyz={y_xyz} -> y_tms={y_tms} path={tile_path} exists={exists} within_bounds={within}")
    if not exists:
        raise HTTPException(status_code=404, detail="Tile not found")
    return FileResponse(tile_path, media_type="image/png")


@app.get("/")
def read_root():
    return {
        "message": "Tile server is running",
        "tiles_template": "/tiles/{z}/{x}/{y}.png",
        "example": "/tiles/0/0/0.png",
    }


