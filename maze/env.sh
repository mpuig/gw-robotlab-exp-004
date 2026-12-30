# Source from this directory. Keep all caches, multiprocessing and user files local.
export HOME="$PWD/.work/home" TMPDIR="$PWD/.work/tmp" UV_CACHE_DIR="$PWD/.work/uv"
export XDG_CACHE_HOME="$HOME/.cache" MPLCONFIGDIR="$HOME/mpl" TORCH_HOME="$HOME/torch"
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH="$(cd ../../gw-robotlab-exp-000/src && pwd)"
export UV_NO_CONFIG=1 UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
mkdir -p "$HOME" "$TMPDIR"
