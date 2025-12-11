FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive


WORKDIR /app

# System deps: Python and GDAL (for gdal2tiles.py)
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pip gdal-bin \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN pip3 install --no-cache-dir -r /app/requirements.txt

# Copy application
COPY app /app/app

# Tiles are provided at runtime via a mounted volume at /tiles
RUN mkdir -p /tiles

EXPOSE 8090

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8090"]


