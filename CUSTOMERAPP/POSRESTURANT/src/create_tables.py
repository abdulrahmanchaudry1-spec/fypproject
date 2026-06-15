from src.views.database import ensure_student_category_column
from sqlalchemy import create_engine


engine = create_engine('mysql+pymysql://root:Usman5666!!@localhost/pos_ss')
ensure_student_category_column(engine)


