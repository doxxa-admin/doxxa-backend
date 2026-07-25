from collections.abc import Generator
from sqlmodel import create_engine, SQLModel, Session

from app.config import settings


ENGINE = create_engine(settings.database_url)

def create_db_and_tables():
    SQLModel.metadata.create_all(bind=ENGINE)

def get_session() -> Generator[Session, None, None]:
    with Session(ENGINE) as session:
        yield session