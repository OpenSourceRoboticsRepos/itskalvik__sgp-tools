#!/usr/bin/env bash
# Two 0.5 x 0.5 degree elevation/bathymetry crops (500 x 500, 1 MB each) from the public
# NOAA NCEI DEM global mosaic. Stand-ins: the datasets of the paper are not in the repository.
set -euo pipefail
out="${1:?usage: fetch_data.sh <output directory>}"
mkdir -p "$out"
url=https://gis.ngdc.noaa.gov/arcgis/rest/services/DEM_mosaics/DEM_global_mosaic/ImageServer/exportImage
opts="bboxSR=4326&imageSR=4326&size=500,500&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image"
curl -fsSL -m 120 "$url?bbox=-89.20,30.00,-88.70,30.50&$opts" -o "$out/mississippi.tif"
curl -fsSL -m 120 "$url?bbox=-70.40,41.10,-69.90,41.60&$opts" -o "$out/nantucket.tif"
sha256sum "$out/mississippi.tif" "$out/nantucket.tif"
