from sqlalchemy import create_engine, MetaData, Table, Column, Integer, inspect
import pytest
from app.database_boot import SchemaBootstrap, startup_error


def test_schema_bootstrap_incremental_and_idempotent():
    engine=create_engine('sqlite://')
    meta=MetaData()
    Table('first',meta,Column('id',Integer,primary_key=True))
    boot=SchemaBootstrap(engine)
    boot.ensure(meta)
    assert set(inspect(engine).get_table_names())=={'first'}
    Table('second',meta,Column('id',Integer,primary_key=True))
    boot.ensure(meta)
    boot.ensure(meta)
    assert set(inspect(engine).get_table_names())=={'first','second'}
    engine.dispose()


def test_existing_database_is_not_recreated(monkeypatch):
    engine=create_engine('sqlite://')
    meta=MetaData()
    Table('first',meta,Column('id',Integer,primary_key=True))
    meta.create_all(engine)
    def forbidden(*args,**kwargs):
        raise AssertionError('existing tables must not be recreated')
    monkeypatch.setattr(meta,'create_all',forbidden)
    boot=SchemaBootstrap(engine,require_existing=True)
    boot.ensure(meta)
    boot.ensure(meta)
    engine.dispose()


def test_migration_guard_fails_closed():
    engine=create_engine('sqlite://')
    meta=MetaData()
    Table('questions',meta,Column('id',Integer,primary_key=True))
    with pytest.raises(RuntimeError,match='expected migrated tables are missing'):
        SchemaBootstrap(engine,require_existing=True).ensure(meta)
    assert inspect(engine).get_table_names()==[]
    engine.dispose()


def test_error_text_never_prints_credentials():
    msg=startup_error('connection',RuntimeError('timeout connecting postgresql://user:SECRET@host/db'))
    assert 'timed out' in msg and 'SECRET' not in msg and 'postgresql://' not in msg


def test_additive_billing_migration_keeps_prior_schema_guard():
    engine=create_engine('sqlite://')
    meta=MetaData()
    Table('users',meta,Column('id',Integer,primary_key=True))
    meta.create_all(engine)
    boot=SchemaBootstrap(engine,require_existing=True)
    boot.ensure(meta)
    Table('live_payment_orders',meta,Column('id',Integer,primary_key=True))
    Table('live_payment_events',meta,Column('id',Integer,primary_key=True))
    group=('live_payment_orders','live_payment_events')
    boot.ensure(meta,additive_group=group)
    assert set(inspect(engine).get_table_names())=={'users',*group}
    # Missing unrelated prior table remains a startup failure.
    Table('existing_content',meta,Column('id',Integer,primary_key=True))
    with pytest.raises(RuntimeError,match='expected migrated tables are missing'):
        boot.ensure(meta,additive_group=group)
    engine.dispose()


def test_partial_additive_ledger_fails_closed():
    engine=create_engine('sqlite://')
    meta=MetaData()
    Table('users',meta,Column('id',Integer,primary_key=True))
    Table('live_payment_orders',meta,Column('id',Integer,primary_key=True))
    meta.create_all(engine)
    boot=SchemaBootstrap(engine,require_existing=True)
    boot.ensure(meta)
    Table('live_payment_events',meta,Column('id',Integer,primary_key=True))
    with pytest.raises(RuntimeError,match='expected migrated tables are missing'):
        boot.ensure(meta,additive_group=('live_payment_orders','live_payment_events'))
    assert 'live_payment_events' not in inspect(engine).get_table_names()
    engine.dispose()
