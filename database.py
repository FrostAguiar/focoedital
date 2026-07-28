import os
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, ForeignKey, Text, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

import sys

if getattr(sys, 'frozen', False):
    # Rodando empacotado pelo PyInstaller (pasta do executável .exe)
    base_dir = os.path.dirname(sys.executable)
else:
    # Rodando em ambiente Python normal (pasta do script)
    base_dir = os.path.dirname(os.path.abspath(__file__))

db_path = os.path.join(base_dir, "study_planner.db")
DATABASE_URL = f"sqlite:///{db_path}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Goal(Base):
    __tablename__ = "goals"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Novas colunas de configuração
    target_subjects = Column(String, nullable=True)  # ex: "Português, Matemática"
    exam_date = Column(String, nullable=True)  # ex: "2026-08-30"

    # Relationships
    topics = relationship("Topic", back_populates="goal", cascade="all, delete-orphan")

class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True, index=True)
    goal_id = Column(Integer, ForeignKey("goals.id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False)
    category = Column(String, nullable=False)  # e.g., "Matemática", "Português"
    frequency_weight = Column(Float, default=0.0)  # Incidence in past exams (0.0 to 1.0 or count)
    
    # Study status checkboxes
    theory_read = Column(Boolean, default=False)
    exercises_done = Column(Boolean, default=False)
    reviewed = Column(Boolean, default=False)
    
    # Progress and calculations
    accuracy_rate = Column(Float, default=0.0)  # Correct answers rate (0.0 to 1.0)
    priority_score = Column(Float, default=0.0)  # Calculated index: weight * (1 - accuracy)
    
    # Scheduling fields
    estimated_hours = Column(Float, default=2.0)  # Estimated study time needed in hours
    scheduled_day = Column(Integer, nullable=True)  # Scheduled day (e.g. 1, 2, 3...)

    # Relationships
    goal = relationship("Goal", back_populates="topics")
    answers = relationship("UserAnswer", back_populates="topic", cascade="all, delete-orphan")

class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="SET NULL"), nullable=True)
    subject = Column(String, nullable=False)  # e.g., "Português"
    topic_name = Column(String, nullable=False)  # Topic name string
    
    text = Column(Text, nullable=False)
    option_a = Column(Text, nullable=False)
    option_b = Column(Text, nullable=False)
    option_c = Column(Text, nullable=False)
    option_d = Column(Text, nullable=False)
    option_e = Column(Text, nullable=False)
    correct_option = Column(String, nullable=False)  # "A", "B", "C", "D", or "E"
    explanation = Column(Text, nullable=True)
    source = Column(String, default="Local")  # "Local" or "Gemini"
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    answers = relationship("UserAnswer", back_populates="question")

class UserAnswer(Base):
    __tablename__ = "user_answers"

    id = Column(Integer, primary_key=True, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False)
    question_id = Column(Integer, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    chosen_option = Column(String, nullable=False)
    is_correct = Column(Boolean, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

    # Relationships
    topic = relationship("Topic", back_populates="answers")
    question = relationship("Question", back_populates="answers")

def init_db():
    Base.metadata.create_all(bind=engine)
    
    # Executa migrações manuais para SQLite se as novas colunas não existirem
    from sqlalchemy import text
    db = SessionLocal()
    try:
        result = db.execute(text("PRAGMA table_info(goals)")).fetchall()
        cols = [r[1] for r in result]
        if "target_subjects" not in cols:
            db.execute(text("ALTER TABLE goals ADD COLUMN target_subjects TEXT"))
            db.commit()
            print("[DB] Adicionada coluna target_subjects em goals")
        if "exam_date" not in cols:
            db.execute(text("ALTER TABLE goals ADD COLUMN exam_date TEXT"))
            db.commit()
            print("[DB] Adicionada coluna exam_date em goals")
    except Exception as e:
        print(f"[DB] Erro ao rodar migrações do banco: {e}")
    finally:
        db.close()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
