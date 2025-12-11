#!/usr/bin/env bash
set -euo pipefail

# Generate slippy-map tiles from a GeoTIFF using gdal2tiles.py
# Usage:
#   ./scripts/generate_tiles.sh INPUT_TIF [OUTPUT_DIR] "ZOOMS" [JOBS] [GDAL_CACHE_MB]
#   If OUTPUT_DIR is omitted, defaults to tilesets/<id>/tiles where <id> is derived from INPUT_TIF filename.
#   If OUTPUT_DIR is provided, it can be any directory (e.g., ./tiles for single-source layout).
# Defaults:
#   INPUT_TIF=./data/2025-S-Betteravia-98.tif
#   OUTPUT_DIR=./tilesets/<id>/tiles (derived from input filename)
#   ZOOMS=10-23
#   JOBS (concurrency) = 8 (or env JOBS)
#   GDAL_CACHE_MB = 8192 (or env GDAL_CACHEMAX)

# Get the project root directory (parent of scripts/)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

INPUT_TIF=${1:-"${PROJECT_ROOT}/data/2026-R-SocialBerry-Gandin.tif"}

# Derive source ID from input filename (basename without .tif extension)
if [ -z "${2:-}" ]; then
  # Default: use tilesets/<id>/tiles layout
  SOURCE_ID=$(basename "${INPUT_TIF}" .tif)
  OUTPUT_DIR="${PROJECT_ROOT}/tilesets/${SOURCE_ID}/tiles"
else
  OUTPUT_DIR="${2}"
fi

ZOOMS=${3:-"10-23"}
JOBS=${4:-${JOBS:-8}}
GDAL_CACHE_MB=${5:-${GDAL_CACHEMAX:-8192}}

# Clean existing tiles if output directory exists to ensure fresh generation
# This ensures old tiles are removed if zoom range or coverage area changes
if [ -d "${OUTPUT_DIR}" ]; then
  echo "Cleaning existing tiles in ${OUTPUT_DIR}..."
  rm -rf "${OUTPUT_DIR}"/*
fi

mkdir -p "${OUTPUT_DIR}"

export GDAL_CACHEMAX=${GDAL_CACHE_MB}

echo "Generating tiles with gdal2tiles.py"
echo "  Input:        ${INPUT_TIF}"
echo "  Output:       ${OUTPUT_DIR}"
echo "  Zooms:        ${ZOOMS}"
echo "  Jobs:         ${JOBS} (if supported by your gdal2tiles)"
echo "  GDAL_CACHEMB: ${GDAL_CACHE_MB}"

# Detect concurrency flag support (-j or --processes); fallback to no parallel flag
HELP_TEXT=$(gdal2tiles.py --help 2>&1 || true)
JOBS_ARGS=()
if echo "${HELP_TEXT}" | grep -qE '(^|\s)-j(,|\s|$)|--jobs'; then
  JOBS_ARGS=(-j "${JOBS}")
elif echo "${HELP_TEXT}" | grep -q -- "--processes"; then
  JOBS_ARGS=(--processes "${JOBS}")
else
  echo "Note: Your gdal2tiles doesn't support parallel jobs; running single-process."
fi

gdal2tiles.py -z "${ZOOMS}" -w none "${JOBS_ARGS[@]}" "${INPUT_TIF}" "${OUTPUT_DIR}"

# If writing into tilesets/<id>/tiles, update metadata.json with zoom ranges
tiles_dir_basename=$(basename "${OUTPUT_DIR}")
parent_dir=$(dirname "${OUTPUT_DIR}")
if [ "${tiles_dir_basename}" = "tiles" ]; then
  meta_dir="${parent_dir}"
  meta_path="${meta_dir}/metadata.json"
  id_basename=$(basename "${meta_dir}")
  # Infer zooms from directory (after generation)
  minzoom="$(ls -1 "${OUTPUT_DIR}" | grep -E '^[0-9]+$' | sort -n | head -n1 || true)"
  maxzoom="$(ls -1 "${OUTPUT_DIR}" | grep -E '^[0-9]+$' | sort -n | tail -n1 || true)"
  
  # Always update metadata.json with current zoom ranges
  cat > "${meta_path}" <<JSON
{
  "id": "${id_basename}",
  "name": "${id_basename}",
  "format": "tms",
  "minzoom": ${minzoom:-null},
  "maxzoom": ${maxzoom:-null}
}
JSON
  echo "Updated metadata.json at ${meta_path}"
fi

echo "Done. Tiles at ${OUTPUT_DIR}"
