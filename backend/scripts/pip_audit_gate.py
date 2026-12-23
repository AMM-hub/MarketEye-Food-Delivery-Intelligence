#!/usr/bin/env python3
"""Dependency-advisory release gate for ``pip-audit`` JSON reports.

Policy
------
1. An advisory with a published fix version is **always** a hard failure: upgrade.
2. An advisory with **no** published fix cannot be resolved by any version pin.
   It fails too, unless it is listed in ``security/accepted-advisories.json``
   with a written rationale, compensating controls, and an expiry date.
3. Everything is printed on every run, accepted or not. Nothing is silenced.

Usage (CI)::

    pip-audit -f json -o "$RUNNER_TEMP/pip-audit-report.json" || true
    python scripts/pip_audit_gate.py "$RUNNER_TEMP/pip-audit-report.json"

Exit codes: ``0`` = every advisory is fixed or explicitly accepted, ``1`` = at
least one blocking advisory (actionable, unaccepted, or accepted-but-expired).
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
import sys
from typing import Any

DEFAULT_ACCEPTANCE_FILE = Path(__file__).resolve().parents[1] / "security" / "accepted-advisories.json"

REQUIRED_ENTRY_FIELDS = ("id", "package", "rationale", "compensating_controls", "reviewed", "expires")


class AcceptanceFileError(ValueError):
    """Raised when the acceptance register is malformed."""


def load_acceptance(path: Path = DEFAULT_ACCEPTANCE_FILE) -> list[dict[str, Any]]:
    """Load and validate the advisory acceptance register."""
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    entries = payload.get("accepted")
    if not isinstance(entries, list):
        raise AcceptanceFileError(f"{path}: 'accepted' must be a list")

    validated: list[dict[str, Any]] = []
    for raw in entries:
        if not isinstance(raw, dict):
            raise AcceptanceFileError(f"{path}: acceptance entries must be objects, got {type(raw).__name__}")
        missing = [field for field in REQUIRED_ENTRY_FIELDS if not str(raw.get(field, "")).strip()]
        if missing:
            raise AcceptanceFileError(f"{path}: entry {raw.get('id', '<no id>')} is missing field(s): {missing}")
        try:
            reviewed = date.fromisoformat(str(raw["reviewed"]))
            expires = date.fromisoformat(str(raw["expires"]))
        except ValueError as exc:  # pragma: no cover - defensive
            raise AcceptanceFileError(f"{path}: entry {raw['id']} has a non-ISO reviewed/expires date") from exc
        if expires < reviewed:
            raise AcceptanceFileError(f"{path}: entry {raw['id']} expires before it was reviewed")
        validated.append(raw)
    return validated


def _advisory_ids(vuln: dict[str, Any]) -> set[str]:
    ids = {str(vuln.get("id", ""))}
    ids.update(str(alias) for alias in vuln.get("aliases") or [])
    return {value for value in ids if value}


def _match_acceptance(
    vuln: dict[str, Any], package: str, entries: list[dict[str, Any]]
) -> dict[str, Any] | None:
    ids = _advisory_ids(vuln)
    for entry in entries:
        if entry["package"].lower() != package.lower():
            continue
        entry_ids = {str(entry["id"])} | {str(alias) for alias in entry.get("aliases") or []}
        if ids & entry_ids:
            return entry
    return None


def evaluate(
    report: dict[str, Any],
    entries: list[dict[str, Any]],
    today: date | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Classify every advisory in a pip-audit JSON report.

    Returns a mapping with ``actionable``, ``unapproved``, ``accepted`` and
    ``stale_acceptances`` buckets. Any entry in the first two is release-blocking.
    """
    today = today or date.today()
    buckets: dict[str, list[dict[str, Any]]] = {
        "actionable": [],
        "unapproved": [],
        "accepted": [],
        "stale_acceptances": [],
    }
    matched_entries: set[str] = set()

    for dependency in report.get("dependencies") or []:
        package = str(dependency.get("name", ""))
        version = str(dependency.get("version", ""))
        for vuln in dependency.get("vulns") or []:
            fix_versions = [str(fix) for fix in (vuln.get("fix_versions") or [])]
            record = {
                "package": package,
                "version": version,
                "id": str(vuln.get("id", "")),
                "aliases": sorted(str(alias) for alias in (vuln.get("aliases") or [])),
                "fix_versions": fix_versions,
            }
            if fix_versions:
                record["reason"] = f"fix available: upgrade {package} to {fix_versions[0]}"
                buckets["actionable"].append(record)
                continue

            entry = _match_acceptance(vuln, package, entries)
            if entry is None:
                record["reason"] = "no published fix and no acceptance record in security/accepted-advisories.json"
                buckets["unapproved"].append(record)
                continue

            matched_entries.add(str(entry["id"]))
            record["accepted_until"] = str(entry["expires"])
            record["rationale"] = str(entry["rationale"])
            record["compensating_controls"] = str(entry["compensating_controls"])
            if date.fromisoformat(str(entry["expires"])) < today:
                record["reason"] = f"acceptance expired on {entry['expires']}; re-review required"
                buckets["unapproved"].append(record)
            else:
                buckets["accepted"].append(record)

    for entry in entries:
        if str(entry["id"]) not in matched_entries:
            buckets["stale_acceptances"].append(
                {"id": str(entry["id"]), "package": str(entry["package"]), "expires": str(entry["expires"])}
            )
    return buckets


def render(buckets: dict[str, list[dict[str, Any]]]) -> str:
    lines: list[str] = []

    def block(title: str, records: list[dict[str, Any]]) -> None:
        lines.append(f"\n== {title} ({len(records)}) ==")
        if not records:
            lines.append("  none")
            return
        for record in records:
            lines.append(f"  - {record['package']} {record.get('version', '')} :: {record['id']}"
                         + (f" (aliases: {', '.join(record['aliases'])})" if record.get("aliases") else ""))
            if record.get("fix_versions"):
                lines.append(f"      fix versions: {', '.join(record['fix_versions'])}")
            if record.get("reason"):
                lines.append(f"      {record['reason']}")
            if record.get("accepted_until"):
                lines.append(f"      accepted until {record['accepted_until']}")
                lines.append(f"      rationale: {record['rationale']}")
                lines.append(f"      compensating controls: {record['compensating_controls']}")

    block("BLOCKING - actionable advisories (fix published)", buckets["actionable"])
    block("BLOCKING - unfixable and unapproved (or expired)", buckets["unapproved"])
    block("ACCEPTED - unfixable advisories with an active, dated acceptance", buckets["accepted"])
    block("STALE - acceptance records matching no finding (please prune)", buckets["stale_acceptances"])
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: pip_audit_gate.py <pip-audit-report.json> [acceptance.json]", file=sys.stderr)
        return 2
    report_path = Path(argv[1])
    acceptance_path = Path(argv[2]) if len(argv) > 2 else DEFAULT_ACCEPTANCE_FILE

    report = json.loads(report_path.read_text(encoding="utf-8"))
    entries = load_acceptance(acceptance_path)
    buckets = evaluate(report, entries)
    print(render(buckets))

    blocking = len(buckets["actionable"]) + len(buckets["unapproved"])
    if blocking:
        print(f"\nRESULT: FAIL - {blocking} blocking advisor{'y' if blocking == 1 else 'ies'}", file=sys.stderr)
        return 1
    print(f"\nRESULT: PASS - 0 blocking advisories, {len(buckets['accepted'])} accepted with active expiry")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main(sys.argv))
