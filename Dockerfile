# CPU replication image for SGP-Tools (adaptive informative path planning benchmark).
#
#   docker build -t osrr/itskalvik__sgp-tools:demo .
#   docker run --init --rm --cpus=2 --memory=6g osrr/itskalvik__sgp-tools:demo
#
# The default command runs benchmarks/AIPP.py's own benchmark class (CMA against
# ContinuousSGP) on a small synthetic terrain and checks the result independently.
# See docker/run_aipp.py --help for the larger runs on real elevation data.
FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 TF_CPP_MIN_LOG_LEVEL=2 \
    TF_ENABLE_ONEDNN_OPTS=0 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl CUDA_VISIBLE_DEVICES=-1 \
    TF_NUM_INTRAOP_THREADS=1 TF_NUM_INTEROP_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1

WORKDIR /opt/sgp-tools
# docker/constraints.txt: the versions that pip resolved on 2026-12-27
COPY requirements.txt docker/constraints.txt ./
RUN pip install -r requirements.txt -c constraints.txt
COPY . .
RUN pip install --no-deps . && useradd -m -u 1001 demo
USER demo
WORKDIR /home/demo
CMD ["python", "/opt/sgp-tools/docker/run_aipp.py", "--dataset", "synthetic", "--waypoints", "10", "--mc", "1", "--plain-kernel"]
