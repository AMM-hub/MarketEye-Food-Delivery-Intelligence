"""Acceptance tests for SHA-pinned CI workflow, security scans, and SECURITY.md policy."""

from pathlib import Path
import re

import yaml


REPO_ROOT = Path(__file__).resolve().parents[2]
CI_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "ci.yml"
SECURITY_POLICY_PATH = REPO_ROOT / "SECURITY.md"

_SHA_PIN_RE = re.compile(
    r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*@[0-9a-f]{40}$"
)
_FORBIDDEN_DEPLOY_RE = re.compile(
    r"(?:\bdocker\s+push\b|\bnpm\s+publish\b|\btwine\s+upload\b|\bgh\s+release\b"
    r"|build-push-action|action-gh-release|\bdeploy\b)",
    re.IGNORECASE,
)


def _load_workflow() -> dict:
    assert CI_WORKFLOW_PATH.is_file(), f"Missing CI workflow at {CI_WORKFLOW_PATH}"
    data = yaml.safe_load(CI_WORKFLOW_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict), "CI workflow must parse to a YAML mapping"
    return data


def _all_steps(wf: dict) -> list[tuple[str, dict]]:
    jobs = wf.get("jobs") or {}
    collected: list[tuple[str, dict]] = []
    for job_id, job in jobs.items():
        if not isinstance(job, dict):
            continue
        for step in job.get("steps") or []:
            if isinstance(step, dict):
                collected.append((job_id, step))
    return collected


def _job_run_text(job: dict) -> str:
    return "\n".join(
        str(step.get("run", ""))
        for step in (job.get("steps") or [])
        if isinstance(step, dict) and step.get("run")
    )


def test_ci_workflow_and_security_policy_exist() -> None:
    """Both .github/workflows/ci.yml and SECURITY.md must exist."""
    assert CI_WORKFLOW_PATH.is_file(), ".github/workflows/ci.yml does not exist"
    assert SECURITY_POLICY_PATH.is_file(), "SECURITY.md does not exist"


def test_ci_triggers_and_readonly_permissions() -> None:
    """CI triggers on push and pull_request with strictly read-only permissions."""
    wf = _load_workflow()
    triggers = wf.get("on", wf.get(True))
    assert isinstance(triggers, dict), "Workflow triggers ('on') must be a mapping"
    assert "push" in triggers, "Workflow must trigger on push"
    assert "pull_request" in triggers, "Workflow must trigger on pull_request"

    top_perms = wf.get("permissions")
    assert top_perms == {"contents": "read"}, (
        f"Top-level permissions must be strictly {{'contents': 'read'}}, got {top_perms!r}"
    )

    jobs = wf.get("jobs") or {}
    assert jobs, "Workflow must define jobs"
    for job_id, job in jobs.items():
        if isinstance(job, dict) and "permissions" in job:
            job_perms = job["permissions"]
            assert isinstance(job_perms, dict), f"Job {job_id} permissions must be a mapping"
            for scope, level in job_perms.items():
                assert str(level).lower() == "read", (
                    f"Job {job_id} escalates permission {scope}={level!r}; only 'read' is allowed"
                )


def test_all_uses_pin_40_char_commit_sha() -> None:
    """Every uses: reference must pin a full 40-char lowercase hexadecimal commit SHA."""
    wf = _load_workflow()
    uses_refs: list[tuple[str, str]] = []
    for job_id, job in (wf.get("jobs") or {}).items():
        if not isinstance(job, dict):
            continue
        if "uses" in job:
            uses_refs.append((f"job:{job_id}", str(job["uses"])))
        for idx, step in enumerate(job.get("steps") or []):
            if isinstance(step, dict) and "uses" in step:
                uses_refs.append((f"{job_id}.step[{idx}]", str(step["uses"])))

    assert uses_refs, "Workflow must contain pinned action uses: entries"
    for location, ref in uses_refs:
        assert _SHA_PIN_RE.match(ref.strip()), (
            f"Unpinned or non-SHA uses reference at {location}: {ref!r}"
        )


def test_backend_job_config() -> None:
    """Backend job uses Python 3.12, editable dev install, empty-SQLite alembic upgrade, and pytest."""
    wf = _load_workflow()
    jobs = wf.get("jobs") or {}
    assert "backend" in jobs, "Workflow must define a 'backend' job"
    backend = jobs["backend"]

    py_versions = [
        str(step.get("with", {}).get("python-version"))
        for step in (backend.get("steps") or [])
        if isinstance(step, dict)
        and "setup-python" in str(step.get("uses", ""))
    ]
    assert "3.12" in py_versions, f"Backend job must use Python '3.12', got {py_versions!r}"

    runs = _job_run_text(backend)
    assert re.search(r"pip\s+install\s+-e\s+[\"']?backend\[dev\][\"']?", runs), (
        "Backend job must run editable dev install: pip install -e \"backend[dev]\""
    )
    assert "alembic upgrade head" in runs, "Backend job must run alembic upgrade head"
    assert "sqlite" in runs.lower(), "Backend job must run alembic upgrade head against empty SQLite"
    assert "pytest -q" in runs, "Backend job must run pytest -q"


def test_postgres_migration_job_config() -> None:
    """PostgreSQL migration job runs alembic upgrade head on clean Postgres 16 with PostGIS & pgvector."""
    wf = _load_workflow()
    jobs = wf.get("jobs") or {}
    pg_jobs = [
        (jid, job)
        for jid, job in jobs.items()
        if isinstance(job, dict) and ("postgres" in jid.lower() or "pg" in jid.lower())
    ]
    assert pg_jobs, "Workflow must define a PostgreSQL migration job"

    _, pg_job = pg_jobs[0]
    runs = _job_run_text(pg_job)
    services_text = str(pg_job.get("services") or "")
    combined = f"{services_text}\n{runs}"

    assert "pgvector" in combined and "16" in combined, (
        "Postgres migration job must use PostgreSQL 16 with pgvector"
    )
    assert "postgis" in combined.lower(), (
        "Postgres migration job must install/enable PostGIS for 0001_initial_market_eye"
    )
    assert "alembic upgrade head" in runs, (
        "Postgres migration job must run alembic upgrade head"
    )


def test_frontend_job_uses_node_24_not_20() -> None:
    """Frontend job uses Node 24 LTS (never Node 20), runs npm ci/build, and forbids arcgisonline."""
    wf = _load_workflow()
    jobs = wf.get("jobs") or {}
    assert "frontend" in jobs, "Workflow must define a 'frontend' job"
    frontend = jobs["frontend"]

    node_versions: list[str] = []
    for _, step in _all_steps(wf):
        if "setup-node" in str(step.get("uses", "")):
            ver = str(step.get("with", {}).get("node-version", ""))
            node_versions.append(ver)
            assert ver != "20" and not ver.startswith("20."), (
                f"Node 20 is EOL and must not be used as node-version (found {ver!r})"
            )

    frontend_node_versions = [
        str(step.get("with", {}).get("node-version", ""))
        for step in (frontend.get("steps") or [])
        if isinstance(step, dict) and "setup-node" in str(step.get("uses", ""))
    ]
    assert "24" in frontend_node_versions, (
        f"Frontend job must use Node 24 LTS, got {frontend_node_versions!r}"
    )

    runs = _job_run_text(frontend)
    assert "npm ci" in runs, "Frontend job must run npm ci"
    assert "npm run build" in runs, "Frontend job must run npm run build"
    assert "arcgisonline" in runs and "grep" in runs, (
        "Frontend job must enforce grep -rn arcgisonline frontend returning empty"
    )


def test_security_job_gitleaks_and_audits() -> None:
    """Security job runs gitleaks (fetch-depth: 0) plus transparent pip-audit and npm audit steps."""
    wf = _load_workflow()
    jobs = wf.get("jobs") or {}
    assert "security" in jobs, "Workflow must define a 'security' job"
    sec = jobs["security"]
    steps = [s for s in (sec.get("steps") or []) if isinstance(s, dict)]

    checkout_steps = [s for s in steps if "actions/checkout@" in str(s.get("uses", ""))]
    assert checkout_steps, "Security job must check out repository"
    assert any(
        str(s.get("with", {}).get("fetch-depth")) == "0" for s in checkout_steps
    ), "Security job checkout must set fetch-depth: 0 for gitleaks"

    assert any(
        "gitleaks/gitleaks-action@" in str(s.get("uses", "")) for s in steps
    ), "Security job must run gitleaks/gitleaks-action"

    pip_audit_steps = [s for s in steps if "pip-audit" in str(s.get("run", ""))]
    npm_audit_steps = [s for s in steps if "npm audit" in str(s.get("run", ""))]
    assert pip_audit_steps, "Security job must run pip-audit"
    assert npm_audit_steps, "Security job must run npm audit"

    # Both report-only full output and blocking high/critical check must remain distinct
    # and must not auto-ignore specific advisories.
    combined_audit_runs = "\n".join(str(s.get("run", "")) for s in pip_audit_steps + npm_audit_steps)
    assert "--ignore-vuln" not in combined_audit_runs, (
        "Audit steps must never auto-ignore vulnerabilities with --ignore-vuln"
    )
    assert any("--audit-level=high" in str(s.get("run", "")) for s in npm_audit_steps), (
        "Security job must include a release-blocking npm audit --audit-level=high step"
    )
    assert any("|| true" in str(s.get("run", "")) for s in npm_audit_steps), (
        "Security job must include a report-only full npm audit step"
    )
    assert len(pip_audit_steps) >= 2 or (
        "|| true" in "\n".join(str(s.get("run", "")) for s in pip_audit_steps)
    ), "Security job must separate/preserve transparent pip-audit reporting"


def test_no_deploy_release_or_publish_steps() -> None:
    """CI workflow must contain zero deploy, release, Docker push, or package publish steps."""
    wf = _load_workflow()
    for job_id, step in _all_steps(wf):
        text = " ".join(
            [
                str(step.get("name", "")),
                str(step.get("uses", "")),
                str(step.get("run", "")),
            ]
        )
        match = _FORBIDDEN_DEPLOY_RE.search(text)
        assert match is None, (
            f"Forbidden deploy/release/publish pattern {match.group(0)!r} in {job_id}"
        )


def test_security_policy_contents() -> None:
    """SECURITY.md must document prototype status, GitHub Security Advisories contact, and dev-only demo logins."""
    assert SECURITY_POLICY_PATH.is_file(), "SECURITY.md must exist"
    text = SECURITY_POLICY_PATH.read_text(encoding="utf-8")

    assert "https://github.com/AMM-hub/MarketEye-Food-Delivery-Intelligence/security/advisories/new" in text
    assert "TODO(owner)" not in text
    assert "APP_ENV=development" in text, (
        "SECURITY.md must state seeded demo logins exist ONLY when APP_ENV=development"
    )
    lowered = text.lower()
    assert "personal portfolio" in lowered or "r&d prototype" in lowered, (
        "SECURITY.md must state MarketEye is a personal portfolio / R&D prototype"
    )
    assert "not a certified production security product" in lowered, (
        "SECURITY.md must state MarketEye is not a certified production security product"
    )
