"""Apply additive PostgreSQL features after SQLAlchemy creates the portable schema."""
from pathlib import Path
from sqlalchemy import inspect, text
from .database import Base, engine
from . import models

def migrate():
    Base.metadata.create_all(engine)
    columns = {
        "lost_found": {
            "verification_question": "VARCHAR(240) NOT NULL DEFAULT ''",
        },
        "claim_requests": {
            "handover_location": "VARCHAR(120) NOT NULL DEFAULT ''",
            "handover_at": "TIMESTAMP",
            "collected_at": "TIMESTAMP",
        },
    }
    with engine.begin() as conn:
        for table, additions in columns.items():
            existing = {column["name"] for column in inspect(conn).get_columns(table)}
            for name, definition in additions.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {definition}"))
    if engine.dialect.name != 'postgresql':
        print('Portable SQLite schema and CampusLoop upgrade ready. PostgreSQL-only vector and RLS migration skipped.')
        return
    sql=Path(__file__).parent.parent.joinpath('migrations/001_postgres.sql').read_text()
    with engine.begin() as conn:
        for statement in sql.split('-- statement'):
            if statement.strip(): conn.execute(text(statement))
        upgrade=Path(__file__).parent.parent.joinpath('migrations/002_campus_upgrade.sql').read_text()
        for statement in upgrade.split('-- statement'):
            if statement.strip(): conn.execute(text(statement))
    print('PostgreSQL extensions, indexes, views, and CampusLoop upgrade ready.')

if __name__=='__main__': migrate()
