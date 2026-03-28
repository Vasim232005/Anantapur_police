from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Float
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime

DATABASE_URL = "sqlite:///./complaints.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, index=True) # Could be session ID
    original_language = Column(String, default="en")
    complaint_type = Column(String, index=True)
    urgency_level = Column(String, default="Normal") # High/Panic, Normal, Low
    location = Column(String)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    structured_data = Column(Text) # JSON string of extracted data
    fir_text = Column(Text) # The generated FIR
    tracking_id = Column(String, unique=True, index=True)
    evidence_description = Column(Text, nullable=True) # AI described evidence
    status = Column(String, default="Pending")
    cryptographic_signature = Column(String, nullable=True) # Tamper-proof hash
    created_at = Column(DateTime, default=datetime.utcnow)

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, index=True)
    action = Column(String) # e.g. "FIR_GENERATED", "VIEWED_BY_OFFICER"
    actor = Column(String) # e.g. "SYSTEM", "OFFICER_123"
    timestamp = Column(DateTime, default=datetime.utcnow)
    ip_address = Column(String, nullable=True)

Base.metadata.create_all(bind=engine)
