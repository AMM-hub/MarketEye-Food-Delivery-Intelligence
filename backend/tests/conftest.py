"""Pytest configuration providing isolated temporary SQLite Main + Custodian DBs."""

from pathlib import Path
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base, CustodianBase
from app.seed.bootstrap import (
    seed_bahrain_groups_and_ownership,
    seed_kiqs,
    seed_measurement_design,
    seed_platforms_and_m19,
    seed_social_ad_examples,
    seed_sources_and_sars,
    seed_tenants_and_users,
    seed_verified_signals,
)


@pytest.fixture()
def db_sessions(tmp_path: Path):
    """Create isolated Main + Custodian SQLite sessions seeded with verified Phase 0 baseline."""
    main_url = f"sqlite:///{tmp_path / 'test_main.db'}"
    cust_url = f"sqlite:///{tmp_path / 'test_custodian.db'}"

    m_engine = create_engine(main_url, connect_args={"check_same_thread": False})
    c_engine = create_engine(cust_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=m_engine)
    CustodianBase.metadata.create_all(bind=c_engine)

    MainSess = sessionmaker(bind=m_engine, autocommit=False, autoflush=False, expire_on_commit=False)
    CustSess = sessionmaker(bind=c_engine, autocommit=False, autoflush=False, expire_on_commit=False)

    mdb = MainSess()
    cdb = CustSess()
    try:
        seed_tenants_and_users(mdb)
        seed_kiqs(mdb)
        seed_sources_and_sars(mdb)
        seed_platforms_and_m19(mdb)
        seed_measurement_design(mdb)
        seed_bahrain_groups_and_ownership(mdb)
        seed_verified_signals(mdb)
        seed_social_ad_examples(mdb)
        mdb.commit()
        yield mdb, cdb
    finally:
        mdb.close()
        cdb.close()
        m_engine.dispose()
        c_engine.dispose()
