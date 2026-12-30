# Source from the workcell directory.
mkdir -p .runtime
export TMPDIR="$PWD/.runtime" UV_CACHE_DIR="$PWD/.runtime/uv" XDG_CACHE_HOME="$PWD/.runtime/cache"
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 UV_NO_CONFIG=1 UV_PYTHON_DOWNLOADS=never
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
unset PYTHONPATH VIRTUAL_ENV
setup() {
    uv venv --python 3.12.11 --no-project ".runtime/$1"
    uv pip install --only-binary :all: --python ".runtime/$1/bin/python" -r dependencies.txt "mujoco==$2"
}
