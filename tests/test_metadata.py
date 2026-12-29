"""Keep the top-level citation version unique and aligned with the package."""

from pathlib import Path
import tomllib


def test_citation_declares_one_package_version():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    lines = (root / "CITATION.cff").read_text(encoding="utf-8").splitlines()
    versions = [line.removeprefix("version:").strip().strip("\"'")
                for line in lines if line.startswith("version:")]
    assert versions == [project["project"]["version"]]
