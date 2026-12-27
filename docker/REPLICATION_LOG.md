---
venue: ICRA
year: 2025
repo: itskalvik__SGP-Tools
url: https://github.com/itskalvik/SGP-Tools
commit: fdb09af
paper: Fully Differentiable Adaptive Informative Path Planning
languages: Python
ros: none
upstream_docker: none
replication_files: CLAUDE.md, Dockerfile, docker/run_aipp.py, docker/constraints.txt, docker/fetch_data.sh
base_image: python:3.11-slim-bookworm
gpu_required: "no"
data: "synthetic (demo); downloaded: two NOAA NCEI elevation crops, 1 MB each, as stand-ins for the paper's unreleased datasets"
demo: "upstream benchmarks/AIPP.py class, CMA against ContinuousSGP with adaptive re-planning, on a small terrain, with independent numpy checks"
run_command: "docker build -t osrr/itskalvik__sgp-tools:demo . && docker run --init --rm --cpus=2 --memory=6g osrr/itskalvik__sgp-tools:demo"
result: partial
result_detail: "Substitute data, reduced grid: ContinuousSGP mean RMSE 0.87-0.97 x CMA in 4 settings; path updates 39-41x faster than CMA as configured upstream (5.7-6.5x with point sensing once a slow bijector is removed from CMA); distance budget exceeded by 14 % in 1 of 6 runs; benchmark needed 3 workarounds"
fixes: "AIPP.py .numpy() on a numpy value; --distance_budget unbound local fname; noise clipped to 1e-4 maps to -inf; dataset not distributed; package versions pinned"
image_size: 3.41 GB
build_minutes: 3
work_minutes: 105
date: "2026-12-27"
---

## Summary

SGP-Tools plans sensing paths by optimizing the inducing points of a sparse Gaussian process. The ICRA 2025 paper
(Jakkala and Akella, doi:10.1109/ICRA55743.2025.11127801) re-plans the path after each visited waypoint while the GP
hyperparameters are learned online. We ran the repository's own benchmark of this paper against its CMA baseline.

The method runs, and in our tests its maps are on average as good as or better than CMA's. As the benchmark is
written, path updates are about 40 times faster than CMA. Most of that gap comes from one slow detail of the CMA
baseline: without it the factor is about 6 with point sensing and 7-10 with continuous sensing. The result is `partial`
because one run broke the distance budget, and because the paper's datasets and full text are not openly available.

## Repository

- `sgptools/`: the library (GPflow 2.10, TensorFlow 2.19). `methods.py` has `ContinuousSGP` (the paper's method) and `CMA`.
- `benchmarks/AIPP.py`: benchmark of this paper, 5-50 waypoints, 10 repetitions, default data `../datasets/mississippi.tif`.
  That file is not in the repository, its history or its tags. The notebooks hold no stored benchmark numbers for this paper.
- The benchmark files appear in v2.0.0 (June 2025), after the paper; the 1.x versions had `benchmark.py`. We used HEAD.

## Steps

1. **Paper.** Crossref confirms title and DOI. OpenAlex lists no open copy, and the authors' PDF link (OpenReview) answers
   HTTP 403, so we stopped there. Claims come from the abstract: "on par with or better than baseline methods while
   being up to two orders of magnitude faster", continuous sensing through streaming sparse GPs, distance budgets.
2. **Data.** Two 500 x 500 crops of the public NOAA NCEI elevation mosaic (Mississippi coast, Nantucket). They are
   stand-ins and are not the paper's files.
3. **Criterion** written before the first run (`criterion.txt`), with a rule for the smaller grid; later notes are dated.
4. **First run failed:** `AIPP.py:195` calls `.numpy()` on a numpy value (`AttributeError`). The same line and the same
   library return value are in v2.0.0, v2.0.3 and v2.0.7. The driver wraps the value.
5. **`--distance_budget`** uses `fname += '_B'` on an unset local variable (`IPP.py:62`, found by reading). The driver sets the flag after construction.
6. **CMA time.** One update took 25-37 s. The benchmark puts a SoftClip transform on the kernel parameters, which CMA
   evaluates again in each of its 500 objective calls: 50 ms per call, against 9 ms without it. The option
   `--plain-kernel` gives CMA the same values without the transform (objective checked equal in every update). The grid below used it.
   A separate run U kept the upstream configuration.
7. **Budget run crashed once** in ContinuousSGP: the noise is clipped to 1e-4, exactly the lower bound of GPflow's
   transform, which becomes -inf. We put a floor of 1.01e-4 and ran that setting again.
8. The continuous-sensing run finished its 12 evaluations and was then killed at the 6 GB limit (memory grows during the
   run and our own check added a large matrix). Its table uses the library's numbers; a shorter run C2 has our own check.
9. Run C2 failed our own 5 % check at first (23 %). Some waypoints lie outside the map; the library moves them to the border
   before drawing the path, and our check did so afterwards. Corrected on the same saved paths, the four differences are 0.4-5.4 %.
   With exactly the same samples our GP and the library's agree to rounding; the rest is the random choice of 1500 samples per path.

## Result

Means of 2 repetitions, 1 thread per process, machine load 2-4. "Start" is the RMSE of the random TSP path before any planning.

| Setting | Waypoints | RMSE CMA | RMSE SGP | RMSE start | CMA s | SGP s | ratio |
|---|---|---|---|---|---|---|---|
| A Mississippi, point | 10 | 0.713 | 0.685 | 0.789 | 42.8 | 6.8 | 6.3 |
| | 30 | 0.437 | 0.384 | 0.659 | 136.1 | 23.8 | 5.7 |
| | 50 | 0.377 | 0.348 | 0.496 | 249.4 | 41.0 | 6.1 |
| B Nantucket, point | 10 | 0.952 | 0.918 | 0.880 | 42.9 | 7.5 | 5.7 |
| | 30 | 0.836 | 0.751 | 0.751 | 143.2 | 23.7 | 6.0 |
| | 50 | 0.760 | 0.605 | 0.710 | 240.1 | 37.5 | 6.4 |
| C Mississippi, continuous | 10 | 0.497 | 0.444 | - | 92.0 | 8.8 | 10.5 |
| | 20 | 0.336 | 0.304 | - | 232.2 | 35.2 | 6.6 |
| | 30 | 0.309 | 0.240 | - | 391.0 | 40.8 | 9.6 |
| D Mississippi, budget | 10 | 0.782 | 0.866 | 0.732 | 58.4 | 9.5 | 6.2 |
| | 20 | 0.872 | 0.860 | 0.794 | 125.5 | 19.6 | 6.4 |
| | 30 | 0.853 | 0.693 | 0.467 | 189.2 | 29.1 | 6.5 |
| U = A, upstream CMA, 1 rep. | 10 | 0.691 | 0.700 | 0.726 | 303.1 | 7.4 | 40.9 |
| | 30 | 0.486 | 0.412 | 0.496 | 985.7 | 25.3 | 39.0 |

| Check (threshold) | Observed | |
|---|---|---|
| C1 mean RMSE SGP / CMA (<= 1.10) | A 0.93, B 0.89, C 0.87, D 0.97 | met |
| C2 speed as upstream (>= 30; faster everywhere) | 39-41; faster in every row | met |
| C3 continuous sensing finishes | 12 of 12 evaluations finite | met |
| C4 our own GP RMSE, point sensing (1 %) | equal to rounding in A, B, D, U | met |
| C4 our own GP RMSE, continuous sensing (5 %) | C2: first 23 %, after correcting our check 5.4 % at most (see step 9) | narrowly not met |
| C4 visited waypoints stay fixed | shift 0 in all recorded runs | met |
| C4 SGP path within budget + 1 % | 5 of 6; one run 157.2 against 137.4 (+14 %) | **not met** |

## How to reproduce

```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/itskalvik__SGP-Tools.git
cd itskalvik__SGP-Tools
docker build -t osrr/itskalvik__sgp-tools:demo .
docker run --init --rm --cpus=2 --memory=6g osrr/itskalvik__sgp-tools:demo      # about 90 seconds
bash docker/fetch_data.sh <data>
docker run --init --rm --cpus=2 --memory=6g -v <data>:/data:ro osrr/itskalvik__sgp-tools:demo \
  python /opt/sgp-tools/docker/run_aipp.py --dataset /data/mississippi.tif --waypoints 10 30 50 --mc 2 --plain-kernel
```
B: `nantucket.tif`. C: `--waypoints 10 20 30 --sampling-rate 8` (use `--mc 1` twice to stay under 6 GB).
D: `--waypoints 10 20 30 --budget`. U: `--waypoints 10 30 --mc 1` without `--plain-kernel` (23 minutes).
CMA reseeds from the clock, so numbers change from run to run.

## Limitations / notes

- 1-2 repetitions instead of 10, two substitute maps, one robot, one baseline. The paper's figures could not be compared.
- Neither planner is kept inside the map. Waypoints outside: A CMA 54 of 180 and SGP 9 of 180; B 14 and 0; C2 4 and 9 of 30;
  D none. The benchmark moves them to the border when it reads the map. This penalizes CMA more than SGP in A and B.
- Under a distance budget both planners gave worse maps than the starting TSP path (SGP in 6 of 6 runs), and on Nantucket
  this also happened at 10 waypoints. Without a budget the planned paths are 2-7 times longer than the TSP path. The benchmark
  computes the TSP path but does not pass it to the planners as `X_init`; they start from unordered k-means points.
  That is a likely cause, which we did not test.
- The multi-robot case, the 3D field-of-view tutorial and the embedded/ROS 2 demonstration of the paper were not run.
- Review (main session): table recomputed from the raw records; all rows match. The second repetition of C at 30 waypoints is only in the
  run's text log, because the process was killed before the JSON file was written. Path lengths recomputed from the saved D paths: the SGP
  overrun (157.2 against 137.4) is confirmed, and CMA also exceeded its budget once, by 3 % (83.2 against 80.6). The `.numpy()`, `fname`
  and 1e-4 clip lines and the missing `X_init` argument were confirmed in the source.
