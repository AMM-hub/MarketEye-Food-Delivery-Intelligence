"""Guard: Alembic revision ids must fit ``alembic_version.version_num`` VARCHAR(32).

PostgreSQL enforces the 32-character limit that SQLite silently ignores, so an
over-long revision id passes the SQLite backend job and only explodes in the
`postgres-migration` CI job with
``psycopg.errors.StringDataRightTruncation: value too long for type character varying(32)``.
"""

from pathlib import Path
import re

VERSIONS_DIR = Path(__file__).resolve().parents[1] / "alembic" / "versions"

# Alembic's default alembic_version.version_num column is VARCHAR(32).
ALEMBIC_VERSION_NUM_MAX = 32

_REVISION_RE = re.compile(r'^revision(?::\s*str)?\s*=\s*"([^"]+)"', re.MULTILINE)
_DOWN_REVISION_RE = re.compile(r'^down_revision(?::[^=]+)?\s*=\s*"([^"]+)"', re.MULTILINE)


def _load_graph() -> tuple[dict[str, str | None], set[str]]:
    revisions: dict[str, str | None] = {}
    files = sorted(VERSIONS_DIR.glob("*.py"))
    assert files, f"No Alembic migration files found in {VERSIONS_DIR}"
    for path in files:
        text = path.read_text(encoding="utf-8")
        rev_match = _REVISION_RE.search(text)
        assert rev_match, f"{path.name} is missing a `revision = \"...\"` assignment"
        down_match = _DOWN_REVISION_RE.search(text)
        revisions[rev_match.group(1)] = down_match.group(1) if down_match else None
    referenced = {down for down in revisions.values() if down}
    return revisions, referenced


def test_revision_ids_fit_postgres_version_num_column() -> None:
    revisions, referenced = _load_graph()

    too_long = {rev: len(rev) for rev in [*revisions, *referenced] if len(rev) > ALEMBIC_VERSION_NUM_MAX}
    assert not too_long, (
        "Alembic revision ids must be <= 32 chars to fit alembic_version.version_num on PostgreSQL; "
        f"offenders: {too_long}"
    )


def test_revision_chain_is_linear_with_single_head() -> None:
    revisions, referenced = _load_graph()

    dangling = sorted(referenced - set(revisions))
    assert not dangling, f"down_revision points at unknown revision(s): {dangling}"

    heads = sorted(set(revisions) - referenced)
    assert len(heads) == 1, f"Expected exactly one migration head, found {heads}"

    # Walking down from the head must visit every migration exactly once (no forks/cycles).
    seen: list[str] = []
    current: str | None = heads[0]
    while current is not None:
        assert current not in seen, f"Cycle detected at revision {current}"
        seen.append(current)
        current = revisions[current]
    assert sorted(seen) == sorted(revisions), (
        "Migration files are not on a single linear chain; unreachable: "
        f"{sorted(set(revisions) - set(seen))}"
    )
