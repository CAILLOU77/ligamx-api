import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

SQLALCHEMY_DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./ligamx.db")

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
