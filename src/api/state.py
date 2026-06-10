import os
import json
from sqlalchemy import create_engine, Column, String, Text
from sqlalchemy.orm import declarative_base, sessionmaker

# Default to a sqlite database in the isolated data directory
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./data/rag_sessions.db")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class SessionHistory(Base):
    __tablename__ = "sessions"

    id = Column(String, primary_key=True, index=True)
    history_json = Column(Text, default="[]")

# Create tables
Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_session_history(db, session_id: str) -> list:
    db_session = db.query(SessionHistory).filter(SessionHistory.id == session_id).first()
    if db_session:
        return json.loads(db_session.history_json)
    return []

def update_session_history(db, session_id: str, new_messages: list):
    db_session = db.query(SessionHistory).filter(SessionHistory.id == session_id).first()
    
    formatted_messages = [
        {"role": m.get("role", "user"), "content": m.get("content", "")}
        for m in new_messages
    ]

    if not db_session:
        db_session = SessionHistory(id=session_id, history_json=json.dumps(formatted_messages))
        db.add(db_session)
    else:
        current_history = json.loads(db_session.history_json)
        current_history.extend(formatted_messages)
        db_session.history_json = json.dumps(current_history)
        
    db.commit()
