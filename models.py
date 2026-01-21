from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String(80), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="judge")  # 'admin' or 'judge'
    active = Column(Boolean, default=True)

    votes = relationship("Vote", back_populates="judge", cascade="all, delete-orphan")

class Vehicle(Base):
    __tablename__ = "vehicles"
    id = Column(Integer, primary_key=True)
    registration_no = Column(Integer, unique=True, nullable=False)

    # NEW FIELDS
    owner_name = Column(String(120), nullable=True)
    phone = Column(String(40), nullable=True)
    under21 = Column(Boolean, default=False)
    make = Column(String(80), nullable=True)
    model = Column(String(80), nullable=True)
    year = Column(String(10), nullable=True)
    category = Column(String(80), nullable=True)

    # store relative path under /static/uploads/...
    photo_path = Column(String(255), nullable=True)

    # keep a free-form description if you still want (optional)
    description = Column(Text, nullable=False, default="")

    active = Column(Boolean, default=True)

    votes = relationship("Vote", back_populates="vehicle", cascade="all, delete-orphan")

class Vote(Base):
    __tablename__ = "votes"
    id = Column(Integer, primary_key=True)
    judge_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)

    # NEW: six category scores (total 100)
    body_paint = Column(Integer, nullable=False, default=1)         # 1-15
    interior = Column(Integer, nullable=False, default=1)           # 1-10
    engine_bay = Column(Integer, nullable=False, default=1)         # 1-15
    safety_reliability = Column(Integer, nullable=False, default=1) # 1-10
    presentation = Column(Integer, nullable=False, default=1)       # 1-40
    display_activity = Column(Integer, nullable=False, default=1)   # 1-10

    locked = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    judge = relationship("User", back_populates="votes")
    vehicle = relationship("Vehicle", back_populates="votes")

    __table_args__ = (UniqueConstraint("judge_id", "vehicle_id", name="uq_vote_per_judge_vehicle"),)

    @property
    def total(self) -> int:
        return (self.body_paint or 0) + (self.interior or 0) + (self.engine_bay or 0) + \
               (self.safety_reliability or 0) + (self.presentation or 0) + (self.display_activity or 0)
