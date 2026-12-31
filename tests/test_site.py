import os
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import FixtureWarehouse

from uk_yearend_spending.release import build_release

ROOT = Path(__file__).parents[1]
SITE = ROOT / "site"
SITE_FILES = [
    "pages",
    "sources",
    "package.json",
    ".npmrc",
    "evidence.config.yaml",
    "evidence.settings.json",
]
NPM = shutil.which("npm")

# On CI (GitHub sets CI=true) a missing toolchain fails the test instead of skipping it
pytestmark = pytest.mark.skipif(
    not os.environ.get("CI") and (NPM is None or not (SITE / "node_modules").is_dir()),
    reason="needs npm on PATH and site/node_modules (run npm ci in site/)",
)


def test_site_builds_on_a_release_from_the_fixtures(
    fixture_warehouse: FixtureWarehouse, tmp_path: Path
) -> None:
    assert fixture_warehouse.dbt_success
    release = build_release(
        "data-2026-11",
        fixture_warehouse.bronze,
        fixture_warehouse.warehouse,
        tmp_path / "release",
        ROOT / "release/allowlist.csv",
    )
    # A copy of the site, so the build doesn't overwrite site/build or site/.evidence
    site = tmp_path / "site"
    site.mkdir()
    for name in SITE_FILES:
        source = SITE / name
        if source.is_dir():
            shutil.copytree(source, site / name)
        else:
            shutil.copy2(source, site / name)
    (site / "node_modules").symlink_to(SITE / "node_modules", target_is_directory=True)
    env = {**os.environ, "EVIDENCE_VAR__release_dir": str(release)}

    for script in ("sources:strict", "build:strict"):
        result = subprocess.run(
            [NPM, "run", script],
            check=False,
            cwd=site,
            env=env,
            capture_output=True,
            text=True,
            timeout=600,
        )
        assert result.returncode == 0, (
            f"npm run {script} failed:\n{result.stdout[-4000:]}\n{result.stderr[-4000:]}"
        )

    for page in (
        "index.html",
        "phasing/index.html",
        "budget-vs-actual/index.html",
        "forecast-accuracy/index.html",
        "what-gets-bought/index.html",
        "data-and-method/index.html",
    ):
        assert (site / "build" / page).is_file(), page
    # Telemetry stays off: the CLI writes this file only when it's on
    assert not [
        path
        for path in site.rglob(".profile.json")
        if "node_modules" not in path.relative_to(site).parts
    ]
