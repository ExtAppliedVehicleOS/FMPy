#!/bin/bash
# Builds the Applied FMPy wheel for Linux x86_64 from this checkout.
#
# Usage: ./build_applied_wheel.sh [output_dir]   (default: dist/)
#
# Run it in the core-stack dev container, which provides python3.10, uv, CMake, a C/C++
# compiler and cargo. The wheel is tagged for the glibc of the build machine.
# SOURCE_DATE_EPOCH is the commit time, so rebuilding a commit from a checkout at the same path
# yields the same wheel (the native binaries embed absolute source paths).
# See APPLIED.md for the Applied changes and how the wheel is published and consumed.
set -euo pipefail

repo=$(cd "$(dirname "$0")" && pwd)
out_dir=$(realpath -m "${1:-${repo}/dist}")
build_dir="${repo}/build/applied"

cd "${repo}"
git submodule update --init --recursive
SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)
export SOURCE_DATE_EPOCH

rm -rf "${build_dir}"
uv venv --quiet --python 3.10 "${build_dir}/venv"
venv_python="${build_dir}/venv/bin/python"
# The native build scripts import fmpy from src/, which needs fmpy's dependencies.
uv pip install --quiet --python "${venv_python}" \
    attrs jinja2 lark lxml msgpack numpy requests toml wheel
export PYTHONPATH="${repo}/src"

(
    cd native
    "${venv_python}" build_cvode.py
    "${venv_python}" build_container_fmu.py
    "${venv_python}" build_binaries.py
    "${venv_python}" build_remoting.py
)

uv build --wheel --python "${venv_python}" --out-dir "${build_dir}/dist"
glibc=$(getconf GNU_LIBC_VERSION | cut -d' ' -f2 | tr . _)
"${venv_python}" -m wheel tags --remove \
    --platform-tag "manylinux_${glibc}_$(uname -m)" "${build_dir}"/dist/*.whl

mkdir -p "${out_dir}"
mv "${build_dir}"/dist/*.whl "${out_dir}/"
sha256sum "${out_dir}"/*.whl
