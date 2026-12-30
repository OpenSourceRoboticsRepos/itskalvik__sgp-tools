# CLAUDE.md

SGP-Tools: Python library (GPflow / TensorFlow 2.19) for sensor placement and informative path planning.
This note covers the IROS 2026 paper "Schur-MI: Fast Mutual Information for Robotic Information Gathering"
(doi:10.1109/IROS61738.2026.11776565, arXiv 2602.12346).

## Architecture
- `sgptools/objectives.py`: `SLogMI` (Standard-MI), `SchurMI`, A-/B-/D-optimality. `cache=True` is the paper's precomputation (PC).
- `sgptools/methods.py`: optimizers. `GreedyObjective` (apricot; `optimizer='naive'` or `'lazy'`), `CMA`, `DifferentiableObjective`, `ContinuousSGP`.
- `sgptools/kernels/`: neural non-stationary kernels (attentive, neural spectral).
- `benchmarks/objectives.py`: the paper's benchmark, 5-100 placements, 10 repetitions, 500 candidates.

## Docker
- `docker build -t osrr/itskalvik__sgp-tools:demo .`
- `docker run --init --rm --cpus=2 --memory=6g osrr/itskalvik__sgp-tools:demo`: offline, about 4 minutes, CPU only.
- `docker/run_schur.py` drives the upstream benchmark class (`grid`, `designs`, `naive`, `attentive`); `--help` lists the options.
- `docker/fetch_data.sh <dir>`: four public NOAA elevation crops (stand-ins; the paper's maps are not in the repo).
- `docker/criterion.txt`: pass criterion, written before the first run. `docker/constraints.txt`: package versions.

## Notes at commit fdb09af
- `../datasets/mississippi.tif` is not distributed.
- The default method list uses plain greedy; Figs. 4 and 5 use lazy greedy (`GreedyObjective.<objective>.lazy`).
- `optimize()` is timed without the constructor, where the precomputation happens (about 0.02 s for 500 candidates).
- `get_smse` divides the squared error by the predictive variance, not by the variance of the targets.
