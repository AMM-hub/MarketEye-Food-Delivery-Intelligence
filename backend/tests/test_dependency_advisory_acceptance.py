"""Tests for the pip-audit release gate and the dated advisory acceptance register.

These tests exist because a blocking ``pip-audit`` step cannot be satisfied by a
dependency pin when upstream has published no fix. The gate therefore treats
"fix available" as always-blocking and allows "no fix exists" to pass *only*
through a written, expiring acceptance entry with compensating controls.
"""

from __future__ import annotations

from datetime import date
import importlib.util
import json
from pathlib import Path
import re

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
GATE_PATH = BACKEND_ROOT / "scripts" / "pip_audit_gate.py"
ACCEPTANCE_PATH = BACKEND_ROOT / "security" / "accepted-advisories.json"
MAX_ACCEPTANCE_WINDOW_DAYS = 180


def _load_gate():
    spec = importlib.util.spec_from_file_location("pip_audit_gate", GATE_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gate = _load_gate()


def _report(*, package: str = "pillow", version: str = "13.0.0", vuln_id: str = "GHSA-rr9w-vmjp-9cg9",
            aliases: list[str] | None = None, fix_versions: list[str] | None = None) -> dict:
    return {
        "dependencies": [
            {
                "name": package,
                "version": version,
                "vulns": [
                    {
                        "id": vuln_id,
                        "aliases": aliases or [],
                        "fix_versions": fix_versions or [],
                        "description": "synthetic test advisory",
                    }
                ],
            }
        ]
    }


def _entry(**overrides) -> dict:
    entry = {
        "id": "GHSA-rr9w-vmjp-9cg9",
        "aliases": ["CVE-2026-137940"],
        "package": "pillow",
        "rationale": "no fixed release published",
        "compensating_controls": "vulnerable API is never imported",
        "reviewed": "2026-12-23",
        "expires": "2027-06-20",
    }
    entry.update(overrides)
    return entry


def test_advisory_with_published_fix_is_always_blocking() -> None:
    buckets = gate.evaluate(_report(fix_versions=["13.0.1"]), [_entry()], today=date(2026, 12, 23))
    assert len(buckets["actionable"]) == 1
    assert buckets["actionable"][0]["fix_versions"] == ["13.0.1"]
    # An acceptance record must never excuse an advisory that has a fix.
    assert buckets["accepted"] == []


def test_unfixable_advisory_without_acceptance_is_blocking() -> None:
    buckets = gate.evaluate(_report(), [], today=date(2026, 12, 23))
    assert buckets["unapproved"] and buckets["unapproved"][0]["id"] == "GHSA-rr9w-vmjp-9cg9"


def test_unfixable_advisory_with_active_acceptance_passes() -> None:
    buckets = gate.evaluate(_report(), [_entry()], today=date(2026, 12, 23))
    assert buckets["actionable"] == [] and buckets["unapproved"] == []
    assert buckets["accepted"] and buckets["accepted"][0]["accepted_until"] == "2027-06-20"


def test_expired_acceptance_is_blocking() -> None:
    buckets = gate.evaluate(_report(), [_entry()], today=date(2027, 6, 21))
    assert buckets["accepted"] == []
    assert buckets["unapproved"] and "expired" in buckets["unapproved"][0]["reason"]


def test_alias_match_resolves_acceptance() -> None:
    report = _report(vuln_id="CVE-2026-137940", aliases=["GHSA-rr9w-vmjp-9cg9"])
    buckets = gate.evaluate(report, [_entry(id="GHSA-rr9w-vmjp-9cg9", aliases=["CVE-2026-137940"])],
                            today=date(2026, 12, 23))
    assert buckets["accepted"] and buckets["unapproved"] == []


def test_acceptance_for_a_different_package_does_not_apply() -> None:
    buckets = gate.evaluate(_report(package="reportlab"), [_entry()], today=date(2026, 12, 23))
    assert buckets["unapproved"] and buckets["accepted"] == []


def test_stale_acceptance_is_reported() -> None:
    buckets = gate.evaluate({"dependencies": [{"name": "pillow", "version": "13.0.0"}]}, [_entry()],
                            today=date(2026, 12, 23))
    assert buckets["stale_acceptances"] and buckets["stale_acceptances"][0]["id"] == "GHSA-rr9w-vmjp-9cg9"


def test_malformed_acceptance_entry_is_rejected(tmp_path: Path) -> None:
    bad = tmp_path / "accepted.json"
    bad.write_text(json.dumps({"accepted": [{"id": "GHSA-x", "package": "pillow"}]}), encoding="utf-8")
    with pytest.raises(gate.AcceptanceFileError, match="missing field"):
        gate.load_acceptance(bad)


def test_repository_acceptance_register_is_valid_and_time_boxed() -> None:
    entries = gate.load_acceptance(ACCEPTANCE_PATH)
    assert entries, "Repo should carry the currently unfixable pillow acceptance record"
    for entry in entries:
        reviewed = date.fromisoformat(entry["reviewed"])
        expires = date.fromisoformat(entry["expires"])
        window = (expires - reviewed).days
        assert 0 < window <= MAX_ACCEPTANCE_WINDOW_DAYS, (
            f"{entry['id']} acceptance window is {window} days; must be <= {MAX_ACCEPTANCE_WINDOW_DAYS}"
        )


def test_accepted_advisory_is_documented_in_security_md() -> None:
    """Every accepted advisory must also be disclosed in prose, not just in JSON."""
    security_md = (REPO_ROOT / "SECURITY.md").read_text(encoding="utf-8")
    for entry in gate.load_acceptance(ACCEPTANCE_PATH):
        for identifier in [entry["id"], *(entry.get("aliases") or [])]:
            assert identifier in security_md, f"{identifier} must be disclosed in SECURITY.md"


def test_pillow_vulnerable_api_is_never_imported() -> None:
    """Compensating control for the accepted pillow advisory must stay true."""
    offenders = []
    for path in (BACKEND_ROOT / "app").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if re.search(r"\bImageMath\b", text):
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert not offenders, (
        "The accepted pillow advisory (CVE-2026-137940) is only tolerable while PIL.ImageMath "
        f"is unused; found ImageMath in: {offenders}"
    )


def test_ci_blocking_audit_step_uses_the_gate() -> None:
    workflow = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "pip_audit_gate.py" in workflow, "Blocking pip-audit step must run the gate script"
    assert "--ignore-vuln" not in workflow, "Ignore flags are forbidden; use the dated acceptance register"
