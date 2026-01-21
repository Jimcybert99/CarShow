# reset_db.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from werkzeug.security import generate_password_hash
import config as cfg
from models import Base, User

engine = create_engine(cfg.DATABASE_URL, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, future=True)

def main():
    # Drop everything, then recreate
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    # Seed default admin
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.username=="adm1n").first():
            db.add(User(
                username="adm1n",
                password_hash=generate_password_hash("trebies99"),
                role="admin",
                active=True
            ))
            db.commit()
        print("✅ Database reset and admin user created.")
    finally:
        db.close()

if __name__ == "__main__":
    main()
