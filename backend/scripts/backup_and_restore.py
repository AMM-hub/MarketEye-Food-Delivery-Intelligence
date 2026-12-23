"""Atomic Hot Backup, SHA-256 Checksum & Quarterly Restore-Verification Script (Directive v2)."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.security import verify_audit_log_chain


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _sqlite_path_from_url(url: str) -> Path:
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        raise ValueError(f"Expected sqlite URL for local hot backup, got '{url}'")
    raw = url[len(prefix):]
    p = Path(raw)
    return p if p.is_absolute() else (Path.cwd() / p).resolve()


def _normalize_pg_url(url: str) -> str:
    return re.sub(r"^postgres(ql)?(\+[^:]+)?://", "postgresql://", url)


def _redact_url_password(url: str) -> str:
    return re.sub(r"://([^:/@]+):([^@]+)@", r"://\1:***@", url)


def _backup_sqlite(name: str, url: str, dest_dir: Path, ts: str) -> dict[str, Any]:
    src = _sqlite_path_from_url(url)
    if not src.exists():
        raise FileNotFoundError(f"Configured {name} database not found: {src}")
    dst = dest_dir / f"{name}_{ts}.db"
    with closing(sqlite3.connect(src)) as s_conn, closing(sqlite3.connect(dst)) as d_conn:
        s_conn.backup(d_conn)
    return {
        "source": str(src),
        "backup_file": str(dst),
        "size_bytes": dst.stat().st_size,
        "sha256": _sha256_file(dst),
    }


def _backup_postgres(name: str, url: str, dest_dir: Path, ts: str) -> dict[str, Any]:
    pg_url = _normalize_pg_url(url)
    dst = dest_dir / f"{name}_{ts}.dump"
    try:
        proc = subprocess.run(
            ["pg_dump", "--format=custom", "--file", str(dst), pg_url],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        raise RuntimeError(f"pg_dump failed for {name} database: {exc}") from exc
    if proc.returncode != 0:
        raise RuntimeError(
            f"pg_dump failed for {name} database (exit {proc.returncode}): {proc.stderr.strip()}"
        )
    return {
        "source": _redact_url_password(pg_url),
        "backup_file": str(dst),
        "size_bytes": dst.stat().st_size,
        "sha256": _sha256_file(dst),
        "format": "pg_dump",
    }


def create_atomic_backup(
    out_dir: Path | None = None,
    main_url: str | None = None,
    custodian_url: str | None = None,
) -> dict[str, Any]:
    """Create atomic hot backups of Main Intelligence DB + Custodian Enclave DB."""
    settings = get_settings()
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest_dir = out_dir or (settings.reports_export_dir.parent / "backups" / ts)
    dest_dir.mkdir(parents=True, exist_ok=True)

    resolved_main = main_url or settings.database_url
    resolved_custodian = custodian_url or settings.custodian_database_url

    artifacts: dict[str, dict[str, Any]] = {}
    for name, url in (("main", resolved_main), ("custodian", resolved_custodian)):
        if url.startswith("sqlite:///"):
            artifacts[name] = _backup_sqlite(name, url, dest_dir, ts)
        elif url.startswith(("postgresql://", "postgresql+", "postgres://")):
            artifacts[name] = _backup_postgres(name, url, dest_dir, ts)
        else:
            raise ValueError(f"Unsupported database URL for {name} backup: {url}")

    manifest_path = dest_dir / "backup_manifest.json"
    manifest = {"created_at_utc": ts, "aws_target_region": settings.aws_region, "artifacts": artifacts}
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"manifest_path": str(manifest_path), **manifest}


def verify_backup_restore(manifest: dict[str, Any]) -> dict[str, Any]:
    """Restore backup files into an isolated sandbox directory and verify PRAGMA integrity & audit chain."""
    artifacts = manifest.get("artifacts")
    if not artifacts:
        raise ValueError("Backup manifest contains no artifacts to verify.")

    results: dict[str, dict[str, Any]] = {}
    with tempfile.TemporaryDirectory(prefix="me_restore_test_") as tmp:
        tmp_dir = Path(tmp)
        for label, meta in artifacts.items():
            b_file = Path(meta["backup_file"])
            actual_sha = _sha256_file(b_file)
            if actual_sha != meta["sha256"]:
                raise RuntimeError(f"Checksum mismatch on {label} backup!")

            if meta.get("format") == "pg_dump" or b_file.suffix == ".dump":
                try:
                    proc = subprocess.run(
                        ["pg_restore", "--list", str(b_file)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                except OSError as exc:
                    raise RuntimeError(f"pg_restore failed for {label} backup: {exc}") from exc
                if proc.returncode != 0:
                    raise RuntimeError(
                        f"pg_restore failed for {label} backup (exit {proc.returncode}): {proc.stderr.strip()}"
                    )
                results[label] = {"format": "pg_dump", "checksum_ok": True, "archive_ok": True}
                continue

            restored = tmp_dir / f"restored_{label}.db"
            with closing(sqlite3.connect(b_file)) as s_conn, closing(sqlite3.connect(restored)) as r_conn:
                s_conn.backup(r_conn)
                pragma = r_conn.execute("PRAGMA integrity_check").fetchone()[0]
                tables = r_conn.execute(
                    "SELECT count(*) FROM sqlite_master WHERE type='table'"
                ).fetchone()[0]

            entry: dict[str, Any] = {"integrity_check": pragma, "tables_count": tables, "checksum_ok": True}
            if label == "main":
                eng = create_engine(f"sqlite:///{restored}", connect_args={"check_same_thread": False})
                Sess = sessionmaker(bind=eng)
                with Sess() as db:
                    entry["audit_chain"] = verify_audit_log_chain(db)
                eng.dispose()
            results[label] = entry
            if pragma != "ok":
                raise RuntimeError(f"SQLite integrity check failed on restored {label}: {pragma}")

    return {"restore_verified": True, "details": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="MARKET EYE atomic backup & restore verification")
    parser.add_argument("--verify", action="store_true", help="Run isolated restore & integrity check")
    args = parser.parse_args()

    manifest = create_atomic_backup()
    out = {"backup": manifest}
    if args.verify:
        out["restore_verification"] = verify_backup_restore(manifest)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
