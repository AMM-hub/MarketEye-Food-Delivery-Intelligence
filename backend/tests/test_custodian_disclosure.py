"""TDD acceptance tests for WP3 Custodian disclosure hardening (Law 31/2018)."""

from datetime import date, datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, inspect, select, text

from app.core.database import get_custodian_db, get_db
from app.engines.custodian_gate import (
    MIN_CONTRIBUTOR_GROUPS,
    MIN_DISTRIBUTION_GROUPS,
    MIN_HISTORICAL_LAG_DAYS,
    export_safe_aggregates,
    ingest_merchant_order_record,
    serialize_merchant_aggregate,
    to_volume_band,
)
from app.main import app
from app.models.custodian import CustodianMerchant, CustodianRawOrder, MerchantAggregate

BACKEND_DIR = Path(__file__).resolve().parents[1]
LEGACY_EXACT_KEYS = (
    "median_weekly_orders",
    "p25_weekly_orders",
    "p75_weekly_orders",
    "avg_net_payout_ratio",
)
APPROVED_BAND_LABELS = {
    "<100",
    "100-249",
    "250-499",
    "500-999",
    "1,000-2,499",
    "2,500+",
}


def _seed_cohort(
    cdb,
    *,
    category: str,
    group_orders: list[int],
    period_start: date,
    period_end: date,
    prefix: str = "M",
    gross_per_order: float = 5.0,
    payout_ratio: float = 0.786,
) -> None:
    """Seed distinct parent CR groups into the Custodian enclave for a given period."""
    for idx, orders in enumerate(group_orders, start=1):
        mid = f"{prefix}-{idx:02d}"
        cr_id = f"CR-{prefix}-{idx:02d}"
        existing = cdb.execute(
            select(CustodianMerchant).where(CustodianMerchant.merchant_id == mid)
        ).scalar_one_or_none()
        if existing is None:
            cdb.add(
                CustodianMerchant(
                    merchant_id=mid,
                    parent_cr_group_id=cr_id,
                    brand_name=f"Brand {mid}",
                    category=category,
                    governorate="CAPITAL",
                    connector_type="POS_CLOUD_A",
                )
            )
            cdb.flush()

        gross = round(orders * gross_per_order, 3)
        net = round(gross * payout_ratio, 3)
        ingest_merchant_order_record(
            cdb,
            {
                "merchant_id": mid,
                "platform_id": "PLAT-BH-SWIFTBITE",
                "period_start": period_start,
                "period_end": period_end,
                "weekly_orders": orders,
                "gross_sales_bhd": f"{gross:.3f}",
                "net_payout_bhd": f"{net:.3f}",
            },
        )


def _fetch_api_aggregates(mdb, cdb) -> dict:
    def _override_main():
        try:
            yield mdb
        finally:
            pass

    def _override_cust():
        try:
            yield cdb
        finally:
            pass

    app.dependency_overrides[get_db] = _override_main
    app.dependency_overrides[get_custodian_db] = _override_cust
    try:
        client = TestClient(app)
        resp = client.get("/api/v1/evidence/custodian-aggregates")
        assert resp.status_code == 200
        return resp.json()
    finally:
        app.dependency_overrides.clear()


def _assert_no_legacy_exact_values(db_row: MerchantAggregate, api_item: dict, engine_item: dict) -> None:
    for key in LEGACY_EXACT_KEYS:
        assert getattr(db_row, key) is None
        assert key not in api_item
        assert key not in engine_item


def test_cohort_4_groups_suppressed(db_sessions):
    mdb, cdb = db_sessions
    p_start = date.today() - timedelta(days=45)
    p_end = date.today() - timedelta(days=38)

    _seed_cohort(cdb, category="Burgers", group_orders=[120, 130, 140, 150], period_start=p_start, period_end=p_end, prefix="C4")
    res = export_safe_aggregates(cdb, mdb, actor_id="custodian_test")

    assert res["cells_evaluated"] == 1
    assert res["cells_released"] == 0
    assert res["cells_suppressed"] == 1
    assert mdb.execute(select(MerchantAggregate)).scalars().all() == []


def test_cohort_5_groups_releases_without_distribution_or_legacy_exact_values(db_sessions):
    mdb, cdb = db_sessions
    p_start = date.today() - timedelta(days=45)
    p_end = date.today() - timedelta(days=38)

    _seed_cohort(
        cdb,
        category="Burgers",
        group_orders=[100, 120, 130, 140, 150],
        period_start=p_start,
        period_end=p_end,
        prefix="C5",
    )
    res = export_safe_aggregates(cdb, mdb, actor_id="custodian_test")

    assert res["cells_released"] == 1
    assert res["cells_suppressed"] == 0
    assert len(res["released_items"]) == 1

    engine_item = res["released_items"][0]
    assert engine_item["contributor_group_count"] == 5
    assert engine_item["distribution_released"] is False
    assert engine_item["p25_weekly_orders_band"] is None
    assert engine_item["median_weekly_orders_band"] is None
    assert engine_item["p75_weekly_orders_band"] is None
    assert engine_item["avg_net_payout_pct_rounded"] is None

    db_row = mdb.execute(select(MerchantAggregate)).scalar_one()
    assert db_row.distribution_released is False
    assert db_row.p25_weekly_orders_band is None
    assert db_row.median_weekly_orders_band is None
    assert db_row.p75_weekly_orders_band is None
    assert db_row.avg_net_payout_pct_rounded is None

    api_payload = _fetch_api_aggregates(mdb, cdb)
    assert api_payload["law_31_2018_safeguards"]["min_cr_groups_per_cell"] == MIN_CONTRIBUTOR_GROUPS
    assert api_payload["law_31_2018_safeguards"]["min_distribution_groups_per_cell"] == MIN_DISTRIBUTION_GROUPS
    assert len(api_payload["items"]) == 1
    api_item = api_payload["items"][0]
    assert api_item["distribution_released"] is False
    assert api_item["p25_weekly_orders_band"] is None
    assert api_item["median_weekly_orders_band"] is None
    assert api_item["p75_weekly_orders_band"] is None
    assert api_item["avg_net_payout_pct_rounded"] is None

    _assert_no_legacy_exact_values(db_row, api_item, engine_item)


def test_cohort_9_groups_still_suppresses_distribution_bands(db_sessions):
    mdb, cdb = db_sessions
    p_start = date.today() - timedelta(days=45)
    p_end = date.today() - timedelta(days=38)

    _seed_cohort(
        cdb,
        category="Pizza",
        group_orders=[110 + i * 10 for i in range(9)],
        period_start=p_start,
        period_end=p_end,
        prefix="C9",
    )
    res = export_safe_aggregates(cdb, mdb, actor_id="custodian_test")

    assert res["cells_released"] == 1
    assert res["cells_suppressed"] == 0
    item = res["released_items"][0]
    assert item["contributor_group_count"] == 9
    assert item["distribution_released"] is False
    assert item["p25_weekly_orders_band"] is None
    assert item["median_weekly_orders_band"] is None
    assert item["p75_weekly_orders_band"] is None
    assert item["avg_net_payout_pct_rounded"] is None


def test_cohort_10_groups_releases_coarse_bands_and_rounded_payout_only(db_sessions):
    mdb, cdb = db_sessions
    p_start = date.today() - timedelta(days=45)
    p_end = date.today() - timedelta(days=38)

    # 10 balanced groups spanning multiple bands (p25 in 100-249, median in 250-499, p75 in 500-999)
    orders = [80, 120, 180, 220, 300, 340, 480, 620, 750, 820]
    _seed_cohort(
        cdb,
        category="Coffee",
        group_orders=orders,
        period_start=p_start,
        period_end=p_end,
        prefix="C10",
        payout_ratio=0.786,
    )
    res = export_safe_aggregates(cdb, mdb, actor_id="custodian_test")

    assert res["cells_released"] == 1
    assert res["cells_suppressed"] == 0
    engine_item = res["released_items"][0]
    assert engine_item["contributor_group_count"] == 10
    assert engine_item["distribution_released"] is True
    assert engine_item["p25_weekly_orders_band"] in APPROVED_BAND_LABELS
    assert engine_item["median_weekly_orders_band"] in APPROVED_BAND_LABELS
    assert engine_item["p75_weekly_orders_band"] in APPROVED_BAND_LABELS
    assert isinstance(engine_item["avg_net_payout_pct_rounded"], int)
    assert engine_item["avg_net_payout_pct_rounded"] == 79

    db_row = mdb.execute(select(MerchantAggregate)).scalar_one()
    assert db_row.distribution_released is True
    assert db_row.p25_weekly_orders_band == engine_item["p25_weekly_orders_band"]
    assert db_row.median_weekly_orders_band == engine_item["median_weekly_orders_band"]
    assert db_row.p75_weekly_orders_band == engine_item["p75_weekly_orders_band"]
    assert db_row.avg_net_payout_pct_rounded == 79

    api_payload = _fetch_api_aggregates(mdb, cdb)
    api_item = api_payload["items"][0]
    assert api_item["distribution_released"] is True
    assert api_item["p25_weekly_orders_band"] == db_row.p25_weekly_orders_band
    assert api_item["median_weekly_orders_band"] == db_row.median_weekly_orders_band
    assert api_item["p75_weekly_orders_band"] == db_row.p75_weekly_orders_band
    assert api_item["avg_net_payout_pct_rounded"] == 79

    _assert_no_legacy_exact_values(db_row, api_item, engine_item)


@pytest.mark.parametrize(
    ("value", "expected_band"),
    [
        (0, "<100"),
        (99, "<100"),
        (100, "100-249"),
        (249, "100-249"),
        (250, "250-499"),
        (499, "250-499"),
        (500, "500-999"),
        (999, "500-999"),
        (1000, "1,000-2,499"),
        (2499, "1,000-2,499"),
        (2500, "2,500+"),
    ],
)
def test_volume_band_boundaries(value: int, expected_band: str):
    assert to_volume_band(value) == expected_band


def test_cohort_15_groups_with_top_band(db_sessions):
    mdb, cdb = db_sessions
    p_start = date.today() - timedelta(days=50)
    p_end = date.today() - timedelta(days=43)

    # 15 balanced groups with orders >= 2500 -> "2,500+"
    orders = [2500 + i * 50 for i in range(15)]
    _seed_cohort(
        cdb,
        category="Arabic Cuisine",
        group_orders=orders,
        period_start=p_start,
        period_end=p_end,
        prefix="C15",
        payout_ratio=0.812,
    )
    res = export_safe_aggregates(cdb, mdb, actor_id="custodian_test")

    assert res["cells_released"] == 1
    assert res["cells_suppressed"] == 0
    item = res["released_items"][0]
    assert item["contributor_group_count"] == 15
    assert item["distribution_released"] is True
    assert item["p25_weekly_orders_band"] == "2,500+"
    assert item["median_weekly_orders_band"] == "2,500+"
    assert item["p75_weekly_orders_band"] == "2,500+"
    assert item["avg_net_payout_pct_rounded"] == 81


@pytest.mark.parametrize(
    ("group_orders", "prefix"),
    [
        ([500, 100, 100, 100, 100], "DOM5"),
        ([1000, 100, 100, 100, 100, 100, 100, 100, 100, 100], "DOM10"),
    ],
)
def test_dominance_over_35_pct_suppressed_for_5_and_10_groups(db_sessions, group_orders, prefix):
    mdb, cdb = db_sessions
    p_start = date.today() - timedelta(days=45)
    p_end = date.today() - timedelta(days=38)

    _seed_cohort(cdb, category="Burgers", group_orders=group_orders, period_start=p_start, period_end=p_end, prefix=prefix)
    res = export_safe_aggregates(cdb, mdb, actor_id="custodian_test")

    assert res["cells_released"] == 0
    assert res["cells_suppressed"] == 1
    assert mdb.execute(select(MerchantAggregate)).scalars().all() == []


@pytest.mark.parametrize("group_count", [5, 10])
def test_lag_under_30_days_suppressed_for_5_and_10_groups(db_sessions, group_count):
    mdb, cdb = db_sessions
    p_start = date.today() - timedelta(days=20)
    p_end = date.today() - timedelta(days=MIN_HISTORICAL_LAG_DAYS - 1)

    _seed_cohort(
        cdb,
        category="Burgers",
        group_orders=[200] * group_count,
        period_start=p_start,
        period_end=p_end,
        prefix=f"LAG{group_count}",
    )
    res = export_safe_aggregates(cdb, mdb, actor_id="custodian_test")

    assert res["cells_evaluated"] == 1
    assert res["cells_released"] == 0
    assert res["cells_suppressed"] == 1
    assert mdb.execute(select(MerchantAggregate)).scalars().all() == []


def test_overlapping_period_query_suppressed_with_differencing_risk(db_sessions):
    mdb, cdb = db_sessions
    p1_start = date.today() - timedelta(days=60)
    p1_end = date.today() - timedelta(days=54)

    _seed_cohort(cdb, category="Burgers", group_orders=[200] * 10, period_start=p1_start, period_end=p1_end, prefix="OV1")
    first = export_safe_aggregates(cdb, mdb, actor_id="custodian_test")
    assert first["cells_released"] == 1

    # Add overlapping period in same category (shifted by 2 days)
    p2_start = p1_start + timedelta(days=2)
    p2_end = p1_end + timedelta(days=2)
    _seed_cohort(cdb, category="Burgers", group_orders=[210] * 10, period_start=p2_start, period_end=p2_end, prefix="OV2")

    second = export_safe_aggregates(cdb, mdb, actor_id="custodian_test")
    assert second["cells_released"] == 0
    assert second["cells_suppressed"] == 1
    assert any(r["reason"] == "OVERLAPPING_OR_DIFFERENCING_RISK" for r in second["suppressed_reasons"])


def test_cohort_churn_entering_and_leaving_same_cell_suppressed(db_sessions):
    mdb, cdb = db_sessions
    p_start = date.today() - timedelta(days=50)
    p_end = date.today() - timedelta(days=43)

    _seed_cohort(cdb, category="Coffee", group_orders=[300] * 10, period_start=p_start, period_end=p_end, prefix="CHURN")
    first = export_safe_aggregates(cdb, mdb, actor_id="custodian_test")
    assert first["cells_released"] == 1

    # One new contributor enters the exact same (category, period_start, period_end) cell -> n changes 10 -> 11
    _seed_cohort(cdb, category="Coffee", group_orders=[320], period_start=p_start, period_end=p_end, prefix="CHURN-NEW")
    second = export_safe_aggregates(cdb, mdb, actor_id="custodian_test")

    assert second["cells_released"] == 0
    assert second["cells_suppressed"] == 1
    assert any(r["reason"] == "OVERLAPPING_OR_DIFFERENCING_RISK" for r in second["suppressed_reasons"])

    # Two contributors leave so cohort shrinks below original 10 -> n changes 10 -> 9
    for mid in ("CHURN-NEW-01", "CHURN-10"):
        row = cdb.execute(
            select(CustodianRawOrder).where(CustodianRawOrder.merchant_id == mid)
        ).scalar_one()
        cdb.delete(row)
    cdb.flush()

    third = export_safe_aggregates(cdb, mdb, actor_id="custodian_test")
    assert third["cells_released"] == 0
    assert third["cells_suppressed"] == 1
    assert any(r["reason"] == "OVERLAPPING_OR_DIFFERENCING_RISK" for r in third["suppressed_reasons"])


def test_serializer_defense_in_depth_suppresses_bands_under_10_groups():
    corrupted = MerchantAggregate(
        aggregate_id="AGG-TEST-DEF",
        category="Burgers",
        period_start=date(2026, 10, 1),
        period_end=date(2026, 10, 7),
        contributor_group_count=9,
        max_contributor_share=0.2,
        median_weekly_orders=123,
        p25_weekly_orders=100,
        p75_weekly_orders=150,
        avg_net_payout_ratio=0.78,
        distribution_released=True,
        median_weekly_orders_band="100-249",
        p25_weekly_orders_band="100-249",
        p75_weekly_orders_band="100-249",
        avg_net_payout_pct_rounded=78,
    )
    out = serialize_merchant_aggregate(corrupted)
    assert out["distribution_released"] is False
    assert out["p25_weekly_orders_band"] is None
    assert out["median_weekly_orders_band"] is None
    assert out["p75_weekly_orders_band"] is None
    assert out["avg_net_payout_pct_rounded"] is None
    for key in LEGACY_EXACT_KEYS:
        assert key not in out


def _run_alembic(args: list[str], main_db_path: Path, cust_db_path: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{main_db_path}"
    env["CUSTODIAN_DATABASE_URL"] = f"sqlite:///{cust_db_path}"
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_empty_sqlite_alembic_upgrade_head_to_0004(tmp_path: Path):
    main_db = tmp_path / "empty_main.db"
    cust_db = tmp_path / "empty_cust.db"

    proc = _run_alembic(["upgrade", "0004_custodian_disclosure"], main_db, cust_db)
    assert proc.returncode == 0, f"alembic upgrade head failed:\n{proc.stdout}\n{proc.stderr}"

    engine = create_engine(f"sqlite:///{main_db}")
    try:
        with engine.connect() as conn:
            ver = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        assert ver == "0004_custodian_disclosure"

        cols = {c["name"]: c for c in inspect(engine).get_columns("merchant_aggregates")}
        for legacy in LEGACY_EXACT_KEYS:
            assert cols[legacy]["nullable"] is True
        for added in (
            "distribution_released",
            "median_weekly_orders_band",
            "p25_weekly_orders_band",
            "p75_weekly_orders_band",
            "avg_net_payout_pct_rounded",
            "suppression_note",
        ):
            assert added in cols
    finally:
        engine.dispose()


def test_pre_0004_schema_migrates_cleanly_to_0004(tmp_path: Path):
    main_db = tmp_path / "pre0004_main.db"
    cust_db = tmp_path / "pre0004_cust.db"

    # Create pre-0004 merchant_aggregates schema with NOT NULL legacy columns & no band columns
    con = sqlite3.connect(main_db)
    try:
        con.execute(
            """
            CREATE TABLE merchant_aggregates (
                aggregate_id VARCHAR(64) PRIMARY KEY,
                category VARCHAR(64) NOT NULL,
                period_start DATE NOT NULL,
                period_end DATE NOT NULL,
                contributor_group_count INTEGER NOT NULL,
                max_contributor_share FLOAT NOT NULL,
                median_weekly_orders INTEGER NOT NULL,
                p25_weekly_orders INTEGER NOT NULL,
                p75_weekly_orders INTEGER NOT NULL,
                avg_net_payout_ratio FLOAT NOT NULL,
                released_at DATETIME NOT NULL
            )
            """
        )
        con.execute(
            """
            INSERT INTO merchant_aggregates (
                aggregate_id, category, period_start, period_end,
                contributor_group_count, max_contributor_share,
                median_weekly_orders, p25_weekly_orders, p75_weekly_orders,
                avg_net_payout_ratio, released_at
            ) VALUES (
                'AGG-PRE-1', 'Burgers', '2026-10-01', '2026-10-07',
                5, 0.25, 150, 120, 180, 0.78, '2026-11-10T00:00:00'
            )
            """
        )
        con.commit()
    finally:
        con.close()

    stamp = _run_alembic(["stamp", "0003_incident_response_table"], main_db, cust_db)
    assert stamp.returncode == 0, f"alembic stamp failed:\n{stamp.stdout}\n{stamp.stderr}"

    up = _run_alembic(["upgrade", "0004_custodian_disclosure"], main_db, cust_db)
    assert up.returncode == 0, f"alembic upgrade head failed:\n{up.stdout}\n{up.stderr}"

    engine = create_engine(f"sqlite:///{main_db}")
    try:
        with engine.connect() as conn:
            ver = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert ver == "0004_custodian_disclosure"

            # Verify existing row survived and new columns exist with expected defaults
            row = conn.execute(
                text(
                    "SELECT distribution_released, median_weekly_orders_band "
                    "FROM merchant_aggregates WHERE aggregate_id = 'AGG-PRE-1'"
                )
            ).one()
            assert bool(row[0]) is False
            assert row[1] is None

            # Verify NULL legacy columns are now accepted
            conn.execute(
                text(
                    """
                    INSERT INTO merchant_aggregates (
                        aggregate_id, category, period_start, period_end,
                        contributor_group_count, max_contributor_share,
                        median_weekly_orders, p25_weekly_orders, p75_weekly_orders,
                        avg_net_payout_ratio, distribution_released, released_at
                    ) VALUES (
                        'AGG-NEW-1', 'Coffee', '2026-10-01', '2026-10-07',
                        10, 0.15, NULL, NULL, NULL, NULL, 1, :ts
                    )
                    """
                ),
                {"ts": datetime.now(timezone.utc).isoformat()},
            )
            conn.commit()

        cols = {c["name"]: c for c in inspect(engine).get_columns("merchant_aggregates")}
        for legacy in LEGACY_EXACT_KEYS:
            assert cols[legacy]["nullable"] is True
        for added in (
            "distribution_released",
            "median_weekly_orders_band",
            "p25_weekly_orders_band",
            "p75_weekly_orders_band",
            "avg_net_payout_pct_rounded",
            "suppression_note",
        ):
            assert added in cols
    finally:
        engine.dispose()
