import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.providers.config import synthetic_mode, validate_configuration

validate_configuration()
SQLALCHEMY_DATABASE_URL = os.environ.get(
    "DATABASE_URL", "sqlite:///./synthetic.db" if synthetic_mode() else "sqlite:///./ligamx.db"
)
if synthetic_mode() and not SQLALCHEMY_DATABASE_URL.startswith("sqlite:///"):
    raise ValueError("Modo synthetic: DATABASE_URL debe ser SQLite local, nunca producción")

# requirements.txt instala psycopg2-binary, no psycopg (versión 3).
# Cambiamos solo el prefijo: credenciales, escapes y query quedan intactos.
for _prefix in ("postgres://", "postgresql://", "postgresql+psycopg://"):
    if SQLALCHEMY_DATABASE_URL.startswith(_prefix):
        SQLALCHEMY_DATABASE_URL = "postgresql+psycopg2://" + SQLALCHEMY_DATABASE_URL[len(_prefix):]
        break

if SQLALCHEMY_DATABASE_URL.startswith("postgresql"):
    # pool_pre_ping evita errores por conexiones que el proveedor cierra al
    # estar idle (muy comun en el plan free de Render). pool_recycle recicla
    # conexiones antes de que el servidor las corte.
    engine = create_engine(
        SQLALCHEMY_DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=300,
    )
else:
    engine = create_engine(
        SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False, "timeout": 30}
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
