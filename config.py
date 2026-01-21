import os

# SQLite by default. Change to MySQL if needed.
# Example MySQL: mysql+pymysql://user:pass@localhost/carshow?charset=utf8mb4
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///carshow.db")

SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-prod")
