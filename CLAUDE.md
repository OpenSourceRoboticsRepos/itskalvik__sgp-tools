# CLAUDE.md

SGP-Tools: Python library (GPflow / TensorFlow 2.19) for sensor placement and informative path planning (IPP)
with sparse Gaussian processes. This note covers the ICRA 2025 paper "Fully Differentiable Adaptive Informative
Path Planning" (Jakkala and Akella, doi:10.1109/ICRA55743.2025.11127801).

## Architecture
- `sgptools/methods.py`: planners. `ContinuousSGP` (the papers' method) optimizes the inducing points of an SGPR with
  L-BFGS-B; `CMA` is the evolutionary baseline (500 evaluations of the SLogMI objective).
- `sgptools/core/transformations.py`: `IPPTransform` (visited waypoints held fixed, continuous sensing, distance budget).
- `sgptools/core/osgpr.py`: streaming sparse GP for online hyperparameters.
- `sgptools/utils/`: datasets (GeoTIFF or synthetic), GP fitting, TSP, metrics.
- `benchmarks/AIPP.py`: benchmark of the ICRA 2025 paper (extends `benchmarks/IPP.py`, the 2024 one).

## Docker
- `docker build -t osrr/itskalvik__sgp-tools:demo .`
- `docker run --init --rm --cpus=2 --memory=6g osrr/itskalvik__sgp-tools:demo` : synthetic terrain, about 2 minutes, CPU only.
- `docker/fetch_data.sh <dir>`: two public NOAA elevation crops (stand-ins; the paper's data files are not in the repo).
- `docker/run_aipp.py --help`: grid, continuous sensing (`--sampling-rate 8`), `--budget`, `--plain-kernel`.
- `docker/constraints.txt`: resolved package versions.

## Known problems at commit fdb09af (worked around in `docker/run_aipp.py`, not edited)
- `benchmarks/AIPP.py:195` calls `.numpy()` on a value that is already numpy (GP parameter mode crashes).
- `benchmarks/IPP.py:62` `fname += '_B'` is an unbound local (`--distance_budget` crashes).
- `../datasets/mississippi.tif` is not distributed.
- CMA evaluates a SoftClip bijector eagerly in every objective call, about 5 times slower than the same kernel without it.
- `benchmarks/AIPP.py:195` clips the noise variance to 1e-4, which GPflow's transform maps to -inf (random crash of ContinuousSGP).
