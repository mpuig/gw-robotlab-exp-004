# Source from full-workcell/. Never activate or install into the pilot runtimes.
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
unset PYTHONPATH VIRTUAL_ENV
root="$PWD/../runs/full-workcell"
mkdir -p "$root"
export TMPDIR="$root" XDG_CACHE_HOME="$root/cache"
py() {
    engine=$1
    shift
    "../workcell/.runtime/$engine/bin/python" -I -B "$@"
}
