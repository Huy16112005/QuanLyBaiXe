
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker


# Xac dinh thu muc goc cua du an
THU_MUC_GOC = Path(__file__).resolve().parents[2]

# Doc thong tin cau hinh tu file .env
load_dotenv(THU_MUC_GOC / ".env")

DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")

# Kiem tra cau hinh co day du khong
if not all([DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD]):
    raise RuntimeError("Thieu thong tin ket noi PostgreSQL trong file .env")


# Tao dia chi ket noi PostgreSQL
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=int(DB_PORT),
    database=DB_NAME,
)

# Tao SQLAlchemy Engine
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    echo=False,
)

# Tao Session Factory cho cac module nghiep vu
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def kiem_tra_ket_noi():
    """Kiem tra ket noi va lay thong tin database."""
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT current_database(), current_user")
        )
        return result.one()


if __name__ == "__main__":
    try:
        ten_database, ten_tai_khoan = kiem_tra_ket_noi()

        print("Ket noi PostgreSQL thanh cong!")
        print(f"Database: {ten_database}")
        print(f"Tai khoan: {ten_tai_khoan}")

    except Exception as loi:
        print("Khong the ket noi PostgreSQL.")
        print(f"Loai loi: {type(loi).__name__}")
