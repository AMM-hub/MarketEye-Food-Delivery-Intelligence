"""Repository hygiene checks for tracked paths, markdown links, real-brand absence, and sensitive artifacts."""

import base64
from pathlib import Path
import re
import subprocess


REPO_ROOT = Path(__file__).resolve().parents[2]

_LOCAL_PATH_PATTERN = re.compile(
    re.escape("C:" + "/Users") + "|" + re.escape("C:" + "\\Users"),
    re.IGNORECASE,
)
_STALE_PROJECT_PATTERN = re.compile(r"\bAnalyt" + r"ica\b", re.IGNORECASE)
_MD_LINK_PATTERN = re.compile(r"\[[^\]]+\]\(([^)]+)\)")

# Base64-encoded real delivery platform, restaurant, bank, press, and commercial vendor tokens
# so the showcase repository contains zero plaintext third-party brand claims even in tests.
_FORBIDDEN_BRAND_TOKENS_B64 = (
    "dGFsYWJhdA==",
    "amFoZXo=",
    "a2VldGE=",
    "YWhsYW4=",
    "ZGVsaXZlcm9v",
    "aHVuZ2Vyc3RhdGlvbg==",
    "c25vb251",
    "YWxhYnJhYWo=",
    "YWwgYWJyYWFq",
    "amFzbWlz",
    "amFzbWkncw==",
    "YWxzaGF5YQ==",
    "YW1lcmljYW5h",
    "a2l0b3Bp",
    "YWwgc2FsYW0=",
    "YWxzYWxhbWJhbms=",
    "ZGVsaXZlcnkgaGVybw==",
    "bWVpdHVhbg==",
    "ZG9vcmRhc2g=",
    "Zm9vZGljcw==",
    "ZGVsaXZlcmVjdA==",
    "dXJiYW5waXBlcg==",
    "Z3J1YnRlY2g=",
    "bWVhc3VyYWJsZS5haQ==",
    "bWVhc3VyYWJsZSBhaQ==",
    "c2Vuc29yIHRvd2Vy",
    "c2Vuc29ydG93ZXI=",
    "ZXVyb21vbml0b3I=",
    "YXJnYWFt",
    "emF3eWE=",
    "YXJhYiBuZXdz",
    "Z3VsZiBuZXdz",
    "a3V3YWl0IHRpbWVz",
    "YXJhYnRpbWVz",
    "d2VmYXE=",
    "bWVuYXN0YXJ0dXBkaWdlc3Q=",
    "bWVhdGVjaHdhdGNo",
    "dHJhZGVhcmFiaWE=",
    "ZHViYWlsZWFkZXJzbWFnYXppbmU=",
    "c3RhcmJ1Y2tz",
    "c2hha2Ugc2hhY2s=",
    "bWNkb25hbGQ=",
    "YnVyZ2VyIGtpbmc=",
    "aGFyZGVl",
    "cG9wZXllcw==",
    "Y2FyaWJvdQ==",
    "Y29zdGEgY29mZmVl",
    "bHVtZWU=",
    "YmluZGFpcmE=",
    "YmxhemUgYnVyZ2Vy",
    "am9obm55IHJvY2tldHM=",
    "emFyb29i",
    "dGF3b29rIG5hdGlvbg==",
    "dGlrdG9r",
    "bW9jaS5nb3Yua3c=",
    "bW9pYy5nb3YuYmg=",
    "c2lqaWxhdC5iaA==",
)
_FORBIDDEN_BRAND_PATTERNS = tuple(
    (token := base64.b64decode(b64).decode("utf-8"), re.compile(re.escape(token), re.IGNORECASE))
    for b64 in _FORBIDDEN_BRAND_TOKENS_B64
)


def _tracked_relative_paths() -> list[Path]:
    """Return all Git-tracked paths relative to the repository root."""
    result = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z"],
        check=True,
        capture_output=True,
    )
    raw_entries = result.stdout.decode("utf-8", errors="strict").split("\0")
    return [Path(entry) for entry in raw_entries if entry]


def test_no_tracked_files_contain_local_paths_or_stale_project_name() -> None:
    """Ensure no tracked file leaks local user paths or standalone stale folder names."""
    violations: list[str] = []
    for rel_path in _tracked_relative_paths():
        full_path = REPO_ROOT / rel_path
        if not full_path.is_file():
            continue
        text = full_path.read_text(encoding="utf-8", errors="ignore")
        for line_no, line in enumerate(text.splitlines(), start=1):
            if _LOCAL_PATH_PATTERN.search(line) or _STALE_PROJECT_PATTERN.search(line):
                violations.append(f"{rel_path.as_posix()}:{line_no}")

    assert not violations, (
        "Tracked files contain local user paths or stale folder references: "
        + ", ".join(violations[:10])
    )


def test_no_tracked_files_contain_real_company_or_vendor_names() -> None:
    """Ensure tracked showcase files carry zero real delivery-platform, brand, bank, or vendor names."""
    violations: list[str] = []
    for rel_path in _tracked_relative_paths():
        if rel_path.name == "package-lock.json":
            continue
        full_path = REPO_ROOT / rel_path
        if not full_path.is_file():
            continue
        text = full_path.read_text(encoding="utf-8", errors="ignore")
        for line_no, line in enumerate(text.splitlines(), start=1):
            for _token, pattern in _FORBIDDEN_BRAND_PATTERNS:
                if pattern.search(line):
                    violations.append(f"{rel_path.as_posix()}:{line_no}")
                    break

    assert not violations, (
        "Tracked files contain disallowed real company/brand/vendor tokens at: "
        + ", ".join(violations[:20])
    )


def test_public_markdown_links_resolve_to_existing_files() -> None:
    """Verify public showcase markdown docs use repository-relative links that resolve cleanly."""
    docs = [
        REPO_ROOT / "README.md",
        REPO_ROOT / "NOTICE.md",
        REPO_ROOT / "SECURITY.md",
        REPO_ROOT / "docs/ARCHITECTURE.md",
        REPO_ROOT / "docs/MAP_TILES.md",
        REPO_ROOT / "docs/EVIDENCE_AUDIT.md",
    ]
    unresolved: list[str] = []
    for doc_path in docs:
        assert doc_path.is_file(), f"Missing public markdown doc: {doc_path}"
        text = doc_path.read_text(encoding="utf-8")
        links = _MD_LINK_PATTERN.findall(text)
        for raw_target in links:
            target = raw_target.strip()
            if target.lower().startswith("file:"):
                unresolved.append(f"{doc_path.name}: local file URI {target}")
                continue
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            path_part = target.split("#", 1)[0]
            resolved = (doc_path.parent / path_part).resolve()
            if not resolved.is_file() or not resolved.is_relative_to(REPO_ROOT.resolve()):
                unresolved.append(f"{doc_path.name}: {target}")

    assert not unresolved, "Unresolved or non-relative markdown links: " + "; ".join(unresolved)


def test_no_tracked_databases_or_env_files() -> None:
    """Ensure SQLite databases and real .env files are not tracked in Git."""
    forbidden_suffixes = {".db", ".sqlite", ".sqlite3"}
    offending: list[str] = []
    for rel_path in _tracked_relative_paths():
        name_lower = rel_path.name.lower()
        if rel_path.suffix.lower() in forbidden_suffixes:
            offending.append(rel_path.as_posix())
        elif name_lower == ".env" or (name_lower.startswith(".env.") and name_lower != ".env.example"):
            offending.append(rel_path.as_posix())

    assert not offending, "Forbidden tracked database or .env files: " + ", ".join(offending)
