
# utils/database.py

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import logging
import os
from sqlalchemy import text

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Update the DATABASE_URL for MySQL
# IMPORTANT: Must match Waiter App DB for real-time sync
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

def get_session():
    """Return a new SQLAlchemy session."""
    return SessionLocal()


