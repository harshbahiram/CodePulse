import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.models.audit import Repository, Scan, Snapshot, User


@pytest.fixture
def store():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    @event.listens_for(engine, "connect")
    def foreign_keys(dbapi_connection, record):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")
    with engine.begin() as conn:
        cfg = Config("alembic.ini")
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    yield engine
    engine.dispose()


def test_migration_matches_models_and_is_repeatable(store):
    with store.begin() as conn:
        cfg = Config("alembic.ini")
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        command.check(cfg)
        assert set(inspect(conn).get_table_names()) == set(Base.metadata.tables) | {"alembic_version"}


def test_scan_cannot_reference_snapshot_of_another_repository(store):
    with Session(store) as db:
        owner = User(email="fixture@example.test", password_hash="test-only")
        db.add(owner)
        db.flush()
        repos = [Repository(owner_id=owner.id, full_name=n, url=f"https://github.com/{n}")
                 for n in ("sample/a", "sample/b")]
        db.add_all(repos)
        db.flush()
        snapshot = Snapshot(repository_id=repos[0].id, branch="main", commit_sha="a"*40, details={})
        db.add(snapshot)
        db.flush()
        db.add(Scan(repository_id=repos[1].id, snapshot_id=snapshot.id, options={}))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        assert db.scalar(select(Scan)) is None
