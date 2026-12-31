import os

from commerce.database import SessionLocal, init_db
from commerce.seed import seed_database

if __name__ == "__main__":
    init_db()
    session = SessionLocal()
    try:
        print(f"SEEDED_ORDERS={seed_database(session, int(os.getenv('COMMERCE_SEED_COUNT', '60000')))}")
    finally:
        session.close()
