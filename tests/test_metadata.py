"""Check version metadata without importing the application."""

from datetime import date
import json
from pathlib import Path
import re
import tomllib


def test_citation_declares_one_package_version():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    lines = (root / "CITATION.cff").read_text(encoding="utf-8").splitlines()
    versions = [line.removeprefix("version:").strip().strip("\"'")
                for line in lines if line.startswith("version:")]
    assert versions == [project["project"]["version"]]


def test_calendar_version_matches_distribution_and_deposit_metadata():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    version = project["version"]
    assert re.fullmatch(r"\d{4}\.\d{2}\.\d{2}(?:\.[1-9]\d*)?", version)
    date.fromisoformat(version[:10].replace(".", "-"))

    package = (root / "src/nockchain_migration/__init__.py").read_text(encoding="utf-8")
    assert re.findall(r"""^__version__ = ["']([^"']+)["']$""", package, re.M) == [version]
    lock = tomllib.loads((root / "uv.lock").read_text(encoding="utf-8"))
    resolved = [p["version"] for p in lock["package"] if p["name"] == project["name"]]
    # Python packaging normalizes leading zeros in release segments.
    assert resolved == [".".join(str(int(field)) for field in version.split("."))]
    for name in ("codemeta.json", ".zenodo.json"):
        assert json.loads((root / name).read_text(encoding="utf-8"))["version"] == version


def test_manuscript_and_changelog_distinguish_plans_from_releases():
    root = Path(__file__).resolve().parents[1]
    manifest = (root / "pyproject.toml").read_text(encoding="utf-8")
    version = tomllib.loads(manifest)["project"]["version"]
    config = (root / "docs/manuscript/config.yaml").read_text(encoding="utf-8")
    assert re.findall(r'^  version: "([^"]+)"$', config, re.M) == [version]
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    headings = re.findall(r"^## \[(\d[^\]]*)\] (.+)$", changelog, re.M)
    assert headings[0][0] == version
    assert sum(number == version for number, _ in headings) == 1
    citation = (root / "CITATION.cff").read_text(encoding="utf-8")
    dates = re.findall(r"^date-released:(.*)$", citation, re.M)
    metadata = json.loads((root / "codemeta.json").read_text(encoding="utf-8"))
    if headings[0][1] == "(planned)":
        assert "  release_status: unreleased" in config.splitlines()
        assert f'  intended_version: "{version}"' in config.splitlines()
        assert not dates and "datePublished" not in metadata
    else:
        assert "  release_status: published" in config.splitlines()
        released = date.fromisoformat(metadata["datePublished"]).isoformat()
        assert headings[0][1] == f"- {released}"
        assert [value.strip().strip("\"'") for value in dates] == [released]
