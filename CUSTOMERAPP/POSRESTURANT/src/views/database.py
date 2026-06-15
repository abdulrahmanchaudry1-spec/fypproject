
# utils/database.py

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import logging
import os
from sqlalchemy import text
from sqlalchemy import inspect
from src.models import Base

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Update the DATABASE_URL for MySQL
DATABASE_URL = os.getenv('DATABASE_URL', 'mysql+pymysql://root:Usman5666!!@localhost:3306/pos_ss')

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,  # To handle stale connections
    echo=True  # Set to False in production to disable SQL query logs
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

def init_db():
    import src.models  # Ensure this imports all models
    src.models.Base.metadata.create_all(bind=engine)
    logger.info("Database tables created successfully.")

def ensure_student_category_column(engine):
    with engine.connect() as conn:
        result = conn.execute(
            text("SHOW COLUMNS FROM student_course_registrations LIKE 'category';")
        )
        if result.fetchone() is None:
            conn.execute(
                text("ALTER TABLE student_course_registrations ADD COLUMN category VARCHAR(20) DEFAULT 'morning';")
            )
            print("Added 'category' column to student_course_registrations.")
        else:
            print("'category' column already exists.")

def ensure_student_columns(engine):
    """
    Ensure all columns defined in the Student model exist in the students table.
    Adds any missing columns automatically.
    """
    student_columns = {
        'name': 'VARCHAR(100) NOT NULL',
        'contact': 'VARCHAR(50)',
        'address': 'VARCHAR(200)',
        'date_of_birth': 'DATE',
        'registration_date': 'DATE',
        'photo_path': 'VARCHAR(255)',
        'academic_details': 'TEXT',
        'father_name': 'VARCHAR(100)',
        'cnic': 'VARCHAR(50)',
        'gender': 'VARCHAR(20)',
        'religion': 'VARCHAR(50)',
        'whatsapp': 'VARCHAR(50)',
        'email': 'VARCHAR(100)',
        'guardian_name': 'VARCHAR(100)',
        'session_morning': 'BOOLEAN DEFAULT 0',
        'session_evening': 'BOOLEAN DEFAULT 0',
        'session_afternoon': 'BOOLEAN DEFAULT 0',
        'certificate_received': 'BOOLEAN DEFAULT 0',
        'certificate_type': 'VARCHAR(100)',
        'certificate_issuer': 'VARCHAR(100)'
    }
    with engine.connect() as conn:
        inspector = inspect(engine)
        columns = [col['name'] for col in inspector.get_columns('students')]
        for col, coltype in student_columns.items():
            if col not in columns:
                conn.execute(text(f"ALTER TABLE students ADD COLUMN {col} {coltype}"))

def get_session():
    """Return a new SQLAlchemy session."""
    return SessionLocal()


