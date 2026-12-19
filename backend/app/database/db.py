from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

settings = get_settings()
database_url = settings.database_url
if database_url.startswith("postgres://"):
    database_url = "postgresql+psycopg://" + database_url.removeprefix("postgres://")
elif database_url.startswith("postgresql://"):
    database_url = "postgresql+psycopg://" + database_url.removeprefix("postgresql://")

connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
engine = create_engine(database_url, connect_args=connect_args, future=True, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app.models import planning  # noqa: F401
    from app.models import chat  # noqa: F401
    from app.models import workspaces  # noqa: F401
    from app.execution.models import execution_models  # noqa: F401
    from app.memory.models import memory_models  # noqa: F401
    from app.integrations.models import integration_models  # noqa: F401
    from app.evaluation.models import eval_models  # noqa: F401
    from app.evidence import evidence_models  # noqa: F401
    from app.governance.models import security_models  # noqa: F401
    from app.ops.models import ops_models  # noqa: F401
    Base.metadata.create_all(bind=engine)
