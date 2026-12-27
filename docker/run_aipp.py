"""Run the upstream AIPP benchmark on a small grid and check it independently.

The benchmark class, planners, GP models and metrics are upstream code
(benchmarks/AIPP.py, sgptools). This driver only chooses the grid, records the
plan after every adaptive update, and recomputes the main numbers with numpy.
"""
import argparse
import json
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import gpflow
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "benchmarks"))

import AIPP  # noqa: E402
from hkb_diamondsquare.DiamondSquare import diamond_square  # noqa: E402
from PIL import Image  # noqa: E402
from scipy.spatial.distance import cdist  # noqa: E402

METHODS = ["CMA", "ContinuousSGP"]


class Noise(float):
    """A float that also answers .numpy()."""

    def numpy(self):
        return np.float64(self)


def get_model_params(*args, **kwargs):
    """AIPP.py calls .numpy() on the noise variance, which the library already
    returns as a numpy value (AttributeError upstream with GP parameters). It then
    clips the noise to 1e-4, exactly the open lower bound of GPflow's transform,
    which becomes -inf and stops ContinuousSGP; hence the floor just above it."""
    loss, noise, kernel = library_get_model_params(*args, **kwargs)
    return loss, Noise(max(noise, 1.01e-4)), kernel


library_get_model_params = AIPP.get_model_params
AIPP.get_model_params = get_model_params


def own_rmse(bench, paths, continuous):
    """RMSE of a zero-mean GP posterior, written without gpflow/sgptools."""
    ds = bench.dataset
    pixels = []
    for path in paths:
        px = path * ds.X_scaler.scale_ + ds.X_scaler.mean_
        # waypoints can lie outside the map; upstream moves them to its border
        px = np.clip(np.rint(px), 0, np.array(ds.y.shape) - 1)
        if continuous:
            dense = []
            for a, b in zip(px[:-1], px[1:]):
                n = int(np.ceil(np.abs(b - a).max())) + 1
                dense.append(np.linspace(a, b, n))
            px = np.concatenate(dense)
        pixels.append(px)
    pix = np.rint(np.concatenate(pixels)).astype(int)
    pix = np.clip(pix, 0, np.array(ds.y.shape) - 1)
    if continuous:
        pix = np.unique(pix, axis=0)
        if len(pix) > 1500:  # upstream also keeps at most 1500 random samples
            pix = np.random.default_rng(0).choice(pix, 1500, replace=False)
    y = ds.y[pix[:, 0], pix[:, 1]]
    x = (pix - ds.X_scaler.mean_) / ds.X_scaler.scale_
    var = float(bench.kernel_opt.variance.numpy())
    ls = float(bench.kernel_opt.lengthscales.numpy())
    noise = float(bench.noise_variance_opt)

    def k(a, b):
        return var * np.exp(-0.5 * cdist(a, b, "sqeuclidean") / ls**2)

    alpha = np.linalg.solve(k(x, x) + noise * np.eye(len(x)), y)
    pred = k(ds.X_test, x) @ alpha
    return float(np.sqrt(np.mean((pred - ds.y_test.ravel()) ** 2)))


@contextmanager
def plain_parameters(cma):
    """Same kernel values without the SoftClip bijector while CMA optimizes.

    The bijector is re-evaluated eagerly in every objective call and takes most
    of CMA's time; the objective value does not change (checked here)."""
    kernel = cma.objective.kernel
    saved = kernel.variance, kernel.lengthscales
    before = cma._objective(cma.X_init)
    kernel.variance = gpflow.Parameter(saved[0].numpy())
    kernel.lengthscales = gpflow.Parameter(saved[1].numpy())
    after = cma._objective(cma.X_init)
    if not np.isclose(before, after, rtol=1e-8):
        raise RuntimeError(f"objective changed: {before} -> {after}")
    try:
        yield
    finally:
        kernel.variance, kernel.lengthscales = saved


def length(path):
    return float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())


class Recorder(AIPP.AIPPBenchmark):
    """Upstream benchmark plus a record of every plan."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.records = []
        self.plain_kernel = False

    def simulate_aipp(self, ipp_model, Xu_init):
        plans = [np.array(Xu_init)]
        optimize = ipp_model.optimize

        def recorded():
            if self.plain_kernel and hasattr(ipp_model, "objective"):
                with plain_parameters(ipp_model):
                    plans.append(np.array(optimize()))
            else:
                plans.append(np.array(optimize()))
            return plans[-1].copy()

        ipp_model.optimize = recorded
        result = super().simulate_aipp(ipp_model, Xu_init)
        offset = 2 if self.sampling_rate > 2 else 1
        shift = 0.0
        for i in range(1, len(plans)):
            n = offset + i - 1  # waypoints already visited at this update
            shift = max(shift, float(np.abs(plans[i][:, :n] - plans[i - 1][:, :n]).max()))
        self.last = {
            "updates": len(plans) - 1,
            "max_shift_visited": shift,
            "init": plans[0].tolist(),
            "final": plans[-1].tolist(),
            "budget": ipp_model.transform.distance_budget,
        }
        return result

    def evaluate(self, solution, num_waypoints, method, budget_satisfied,
                 ipp_time, param_time):
        super().evaluate(solution, num_waypoints, method, budget_satisfied,
                         ipp_time, param_time)
        res = self.results[num_waypoints][method]
        cont = self.sampling_rate > 2
        budget = self.last["budget"]
        self.last.update(
            waypoints=num_waypoints, method=method,
            rmse_lib=res["RMSE"][-1],
            rmse_own=own_rmse(self, np.asarray(solution), cont),
            rmse_init=own_rmse(self, np.array(self.last["init"]), cont),
            ipp_time=ipp_time, param_time=param_time,
            budget=None if budget is None else float(budget),
            lengths=[length(p) for p in np.asarray(solution)],
            init_lengths=[length(np.array(p)) for p in self.last["init"]],
            load=os.getloadavg()[0])
        self.records.append(self.last)
        Path(f"{self.fname}_records.json").write_text(json.dumps(self.records))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", default="synthetic", help="synthetic or a .tif file")
    ap.add_argument("--waypoints", type=int, nargs="+", default=[10])
    ap.add_argument("--mc", type=int, default=1)
    ap.add_argument("--robots", type=int, default=1)
    ap.add_argument("--sampling-rate", type=int, default=2)
    ap.add_argument("--budget", action="store_true")
    ap.add_argument("--plain-kernel", action="store_true",
                    help="give CMA the kernel without the SoftClip bijector (faster, same objective)")
    ap.add_argument("--out", default=os.environ.get("OUT_DIR"))
    ap.add_argument("--name", default="demo")
    args = ap.parse_args()
    out = Path(args.out or tempfile.mkdtemp(prefix="aipp_"))
    os.chdir(out)  # upstream writes its json into the working directory
    path = args.dataset
    if path == "synthetic":
        terrain = diamond_square(shape=(200, 200), min_height=0, max_height=30,
                                 roughness=0.5, random_seed=0)
        path = str(out / "synthetic.tif")
        Image.fromarray(terrain.astype(np.float32)).save(path)

    AIPP.methods = METHODS  # upstream's run() reads this module global
    # --distance_budget crashes upstream in IPP.py (`fname += '_B'`, an unbound
    # local), so the flag is set after construction; everything else is the same.
    bench = Recorder(path, args.mc, args.robots, 350 if args.robots == 1 else 150,
                     args.sampling_rate, args.waypoints, METHODS, False,
                     tsp_time_limit=30,
                     param_model_type="GP" if args.sampling_rate == 2 else "SSGP")
    bench.distance_budget = args.budget
    bench.plain_kernel = args.plain_kernel
    bench.fname = args.name
    bench.run()

    print(f"\n[demo] {args.name}: {path}, {args.mc} repetition(s), means")
    print("[demo]  wp  method         RMSE   own    init   length  IPP s  param s")
    mean = {}
    for wp in args.waypoints:
        for m in METHODS:
            rs = [r for r in bench.records if r["waypoints"] == wp and r["method"] == m]
            v = [np.mean([r[c] for r in rs]) for c in
                 ("rmse_lib", "rmse_own", "rmse_init", "lengths", "ipp_time", "param_time")]
            mean[wp, m] = v
            print(f"[demo] {wp:3d}  {m:13s} {v[0]:.4f} {v[1]:.4f} {v[2]:.4f} {v[3]:7.1f} {v[4]:6.2f} {v[5]:6.2f}")
        print(f"[demo]      IPP time CMA/SGP = {mean[wp, 'CMA'][4] / mean[wp, 'ContinuousSGP'][4]:.1f}")
    quality = (np.mean([mean[w, "ContinuousSGP"][0] for w in args.waypoints])
               / np.mean([mean[w, "CMA"][0] for w in args.waypoints]))
    tol = 0.05 if args.sampling_rate > 2 else 0.01
    err = max(abs(r["rmse_own"] / r["rmse_lib"] - 1) for r in bench.records)
    shift = max(r["max_shift_visited"] for r in bench.records)
    over = max([max(r["lengths"]) / r["budget"] - 1 for r in bench.records
                if r["budget"] and r["method"] == "ContinuousSGP"], default=None)
    checks = {
        "RMSE SGP/CMA <= 1.10": (quality, quality <= 1.10),
        f"own RMSE within {tol:.0%}": (err, err <= tol),
        "visited waypoints fixed": (shift, shift <= 1e-9),
        "SGP faster than CMA": (min(mean[w, "CMA"][4] / mean[w, "ContinuousSGP"][4]
                                    for w in args.waypoints),) * 2,
    }
    speed = checks["SGP faster than CMA"][0]
    checks["SGP faster than CMA"] = (speed, speed > 1)
    if args.budget:
        checks["SGP length <= budget + 1 %"] = (over, over <= 0.01)
    for name, (value, ok) in checks.items():
        print(f"[demo] {'ok  ' if ok else 'FAIL'} {name}: {value:.3g}")
    passed = all(bool(ok) for _, ok in checks.values())
    print(f"[demo] RESULT: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
