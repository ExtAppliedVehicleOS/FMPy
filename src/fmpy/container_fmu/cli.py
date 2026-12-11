import os
import shutil
import zipfile
from pathlib import Path


from fmpy.container_fmu import Configuration, write_configuration
from fmpy.model_description import write_model_description, CoSimulation


def create_container_fmu(config: Configuration, unzipdir: Path, filename: Path) -> None:

    shutil.rmtree(unzipdir)
    os.makedirs(unzipdir)

    # extract nested FMUs to resources/
    for component in config.components:
        fmu_path = Path(component.filename)
        with zipfile.ZipFile(fmu_path, "r") as zip_file:
            zip_file.extractall(unzipdir / "resources" / fmu_path.stem)

    # augment the model description
    config.modelDescription.coSimulation.modelIdentifier="container_fmu"

    for i, variable in enumerate(config.modelDescription.modelVariables):
        variable.valueReference = i

    # write the modelDescription.xml
    write_model_description(config.modelDescription, unzipdir / "modelDescription.xml")

    write_configuration(config, unzipdir / "resources" / "container.json")

    binaries_dir = Path(__file__).parent / "binaries"

    copied = 0

    for platform_tuple, fmi2_platform, shared_library in [
        ("aarch64-darwin", "darwin64", "container_fmu.dylib"),
        ("x86_64-darwin", "darwin64" ,"container_fmu.dylib"),
        ("x86_64-linux", "linux64", "container_fmu.so"),
        ("x86_64-windows", "win64", "container_fmu.dll"),
    ]:
        src = binaries_dir / platform_tuple / shared_library
        # Applied: wheels built by build_applied_wheel.sh only contain the Linux binary.
        if not src.is_file():
            continue
        platform_dir = platform_tuple if config.modelDescription.fmiMajorVersion > 2 else fmi2_platform
        os.makedirs(unzipdir / "binaries" / platform_dir, exist_ok=True)
        shutil.copyfile(
            src=src,
            dst=unzipdir / "binaries" / platform_dir / shared_library
        )
        copied += 1

    if copied == 0:
        raise Exception(f"No Container FMU binaries found in {binaries_dir}.")

    shutil.make_archive(
        base_name=str(unzipdir / "Container"), format="zip", root_dir=unzipdir
    )

    os.rename(src=str(unzipdir / "Container.zip"), dst=filename)
