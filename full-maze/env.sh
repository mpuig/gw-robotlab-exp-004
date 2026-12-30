# Source from full-maze/. Keep uv's existing shared cache, isolate user files.
work=$(cd ../runs/full-maze && pwd)
export UV_CACHE_DIR="$(uv cache dir)"
export HOME="$work/home" TMPDIR="$work/tmp" XDG_CACHE_HOME="$work/home/.cache"
export MPLCONFIGDIR="$HOME/mpl" TORCH_HOME="$HOME/torch" UV_NO_CONFIG=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH="$PWD/../maze:$(cd ../../gw-robotlab-exp-000/src && pwd)"
mkdir -p "$HOME" "$TMPDIR"
