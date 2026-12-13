# Applied FMPy

This branch is upstream FMPy plus the few changes Applied needs. Core-stack installs it as a
prebuilt wheel, `fmpy==<upstream version>+applied.<n>`, pinned in
`vehicle_os/tools/build/requirements.in` and published only to `vos-pypi-dev-local`.

Branches are named `applied/v<upstream version>` and start from the upstream release tag. To move
to a new upstream release, branch from its tag and re-apply the changes below that are still
needed.

## Changes from upstream

- `pyproject.toml`
  - The version has the `+applied.<n>` local suffix.
  - The `numpy`, `lxml` and `msgpack` floors are lowered to the versions the core-stack
    `vehicle_os` lock pins. That lock keeps numpy 1.x for torch, pandas, scipy, matplotlib and
    pyarrow.
  - `cmake` and `nbformat` move to the `compile` and `notebook` extras. FMPy needs them only to
    compile FMUs from source and to create notebooks.
  - The wheel force-includes only the Linux x86_64 binaries.
- `src/fmpy/container_fmu/cli.py`: `create_container_fmu` copies the Container FMU binaries
  that exist, and fails if there are none. Upstream copies all four platforms unconditionally.
- `native/container-fmu/vendor/fmi-rs`: fmi-rs 0.1.0, which the Container FMU uses to load the
  nested FMUs, with one fix. It passed `fmi2Instantiate` a pointer to callback functions on the
  stack. FMI 2 allows an FMU to keep that pointer, and FMUs that do (e.g. Dymola exports)
  crashed on their first callback. `FMU2` now keeps the callbacks on the heap until the
  instance is freed. `native/container-fmu/Cargo.toml` uses the vendored crate through
  `[patch.crates-io]` and excludes `vendor` from the workspace, and `.gitignore` un-ignores the
  crate's `build/` source directory; drop all three once a fixed fmi-rs is released.
- `build_applied_wheel.sh` and this file.

## Build the wheel

Run it in the core-stack dev container, which has python3.10, uv, CMake, a C/C++ compiler and
cargo (for the Rust Container FMU):

```bash
./build_applied_wheel.sh [output_dir]
```

The script builds the native binaries (SUNDIALS, the Container FMU, logging, remoting), then the
wheel, and prints the wheel's sha256. `SOURCE_DATE_EPOCH` is the commit time, so rebuilding a
commit yields the same wheel, as long as the checkout is at the same path: the native binaries
embed absolute source paths. The wheel is tagged for the glibc of the build machine.

## Use it in core-stack

1. Upload the wheel to `vos-pypi-dev-local` with the commit it was built from as Artifactory
   properties. Build from a clean checkout of the branch and push it first: the command reads the
   version, branch and commit from the checkout, so they are only right for a wheel built from
   that `HEAD` (in the default `dist/`). Published wheels are never overwritten, so bump
   `+applied.<n>` for every new build. In the core-stack dev container, from `/stack/vehicle_os`:

   ```bash
   FMPY=/stack/<path to this checkout>
   VERSION=$(sed -n 's/^version = "\(.*\)"$/\1/p' "$FMPY/pyproject.toml")
   moz upload_to_jfrog --type=whl "$FMPY"/dist/fmpy-"$VERSION"-py3-none-manylinux_*_x86_64.whl \
       --property vcs.url=https://github.com/ExtAppliedVehicleOS/FMPy \
       --property vcs.branch="$(git -C "$FMPY" rev-parse --abbrev-ref HEAD)" \
       --property vcs.revision="$(git -C "$FMPY" rev-parse HEAD)"
   ```

   To find the commit a published wheel was built from, read its `vcs.revision` property in
   Artifactory.

2. Set the version in `vehicle_os/tools/build/requirements.in`, delete the `fmpy` entry from
   `vehicle_os/tools/build/requirements_compiled_py310.txt` so pip-compile hashes the new
   wheel, and re-lock:

   ```bash
   bazel run //tools/build:requirements.update -- \
       --extra-index-url=https://download.pytorch.org/whl/cu121 \
       --extra-index-url=https://appliedintuition.jfrog.io/artifactory/api/pypi/vos-pypi-dev-local/simple/
   ```

3. Regenerate the gazelle Python manifest, which records a hash of the lock:

   ```bash
   bazel run //tools/build:gazelle_python_manifest.update
   ```
