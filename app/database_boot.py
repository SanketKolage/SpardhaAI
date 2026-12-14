"""Bounded, credential-safe schema initialization for local and cloud Postgres."""
from sqlalchemy import inspect, text


def startup_error(stage, exc):
    # Exception messages may contain connection strings or account identifiers.
    original = getattr(exc, 'orig', exc)
    detail = str(original).lower()
    sqlstate = getattr(original, 'sqlstate', None)
    if 'timeout' in detail or 'timed out' in detail:
        reason = 'connection or query timed out'
    elif 'could not translate host' in detail or 'name or service not known' in detail or 'name resolution' in detail:
        reason = 'database host could not be resolved'
    elif 'authentication' in detail or sqlstate in ('28P01', '28000'):
        reason = 'database authentication failed'
    elif 'permission denied' in detail or sqlstate == '42501':
        reason = 'database role lacks required permissions'
    elif 'ssl' in detail or 'tls' in detail or 'channel binding' in detail:
        reason = 'TLS or channel-binding error'
    elif 'connection refused' in detail or 'network is unreachable' in detail:
        reason = 'database network connection unavailable'
    elif isinstance(exc, MissingMigrationSchema):
        reason = 'expected migrated tables are missing; check Neon branch/database'
    elif 'migrated question bank is empty' in detail:
        reason = 'expected migrated question bank is empty; check Neon branch/database'
    else:
        reason = type(original).__name__
    return f'Database startup failed at {stage}: {reason}'


class MissingMigrationSchema(RuntimeError):
    pass


class SchemaBootstrap:
    """Inspect existing tables once. Avoid repeated full-schema scans on a remote DB.

    Each module registers models gradually. Only missing tables are created; all
    existing tables and contents remain untouched. In migration mode, fail closed
    instead of accidentally creating an empty database on the wrong branch.
    """
    def __init__(self, engine, require_existing=False):
        self.engine = engine
        self.require_existing = require_existing
        self.known = None

    def ensure(self, metadata, *, additive_group=()):
        required = set(metadata.tables)
        if self.known is not None and required <= self.known:
            return
        stage = 'connecting and checking schema' if self.known is None else 'checking additional tables'
        try:
            if self.known is None:
                host = (self.engine.url.host or '').lower()
                provider = 'Neon' if host.endswith(('.neon.tech', '.neon.com')) else self.engine.dialect.name
                print(f'Database startup: checking connection and schema ({provider})', flush=True)
            with self.engine.begin() as conn:
                if self.engine.dialect.name == 'postgresql':
                    conn.execute(text("SET LOCAL statement_timeout = '15s'"))
                    conn.execute(text("SET LOCAL lock_timeout = '5s'"))
                known = set(inspect(conn).get_table_names()) if self.known is None else set(self.known)
                missing = required - known
                if missing and self.require_existing:
                    # Only explicitly registered new table groups may be installed,
                    # after the original schema has been checked. A partially
                    # missing group is a damaged schema, not a fresh migration.
                    group = set(additive_group)
                    if self.known is None or not group or missing != group or group & known:
                        raise MissingMigrationSchema()
                if missing:
                    stage = 'creating missing tables'
                    metadata.create_all(bind=conn, tables=[metadata.tables[n] for n in missing])
            self.known = known | required
            if stage == 'connecting and checking schema':
                print('Database startup: existing schema connection confirmed', flush=True)
        except Exception as exc:
            message = startup_error(stage, exc)
            print(message, flush=True)
            raise RuntimeError(message) from None
