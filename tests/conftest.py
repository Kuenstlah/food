"""Shared helpers: isolated repo copy + synthetic OFF export rows."""
import csv
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture
def repo(tmp_path):
    """Copy of scripts/ + config/ (+ empty data/) so scripts write into tmp, not the real repo."""
    shutil.copytree(ROOT / "scripts", tmp_path / "scripts")
    shutil.copytree(ROOT / "config", tmp_path / "config")
    (tmp_path / "data").mkdir()
    (tmp_path / "config" / "include_codes.csv").write_text("code,type,note\n", encoding="utf-8")
    (tmp_path / "config" / "dup_overrides.csv").write_text("code,dup_of,note\n", encoding="utf-8")
    return tmp_path


def run(repo, script, *args):
    return subprocess.run([sys.executable, str(repo / "scripts" / script), *args],
                          cwd=repo, capture_output=True, text=True)


def off_row(code, name, cats, sugar=3, fat=1, brand=None, country="en:germany", kcal=60, prot=10):
    """One row of the OFF CSV export (tab separated, only the columns off_export reads)."""
    return {"code": code, "product_name": name, "brands": brand or f"Brand{code}",
            "countries_tags": country, "categories_tags": cats,
            "sugars_100g": "" if sugar is None else str(sugar), "fat_100g": "" if fat is None else str(fat),
            "proteins_100g": str(prot), "energy-kcal_100g": str(kcal), "last_modified_t": "1700000000"}


def write_off(path, rows):
    from off_export import OFF_COLS
    with open(path, "w", encoding="utf-8") as f:
        f.write("\t".join(OFF_COLS) + "\n")
        for r in rows:
            f.write("\t".join(r.get(c, "") for c in OFF_COLS) + "\n")
    return path


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
