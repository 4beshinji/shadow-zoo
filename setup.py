"""Package the single source canonical provenance schema byte for byte."""

from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildPy(build_py):
    def get_source_files(self) -> list[str]:
        return [*super().get_source_files(), "schemas/dataset_provenance_v1.json"]

    def run(self) -> None:
        super().run()
        source = Path(__file__).parent / "schemas/dataset_provenance_v1.json"
        destination = Path(self.build_lib) / "shadow_zoo/_schemas/dataset_provenance_v1.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source.read_bytes())
        if destination.read_bytes() != source.read_bytes():
            raise RuntimeError("Canonical provenance schema copy differs")


setup(
    cmdclass={"build_py": BuildPy},
    package_data={"shadow_zoo": ["schemas/report_v2.json"]},
)
