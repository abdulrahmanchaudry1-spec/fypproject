#!/usr/bin/env python3
"""Initialize the database and create tables"""

from models import Base, engine, SessionLocal, User, UserRoleEnum
import bcrypt

def init_db():
    # Create all tables
    Base.metadata.create_all(bind=engine)
    print("Database tables created.")

    # Create admin user if not exists
    session = SessionLocal()
    try:
        admin_user = session.query(User).filter_by(username='admin').first()
        if not admin_user:
            # Hash the password
            hashed = bcrypt.hashpw('admin123'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            admin_user = User(
                username='admin',
                password=hashed,
                email='admin@example.com',
                first_name='Admin',
                last_name='User',
                role='admin'
            )
            session.add(admin_user)
            session.commit()
            print("Admin user created with username 'admin' and password 'admin123'.")
        else:
            print("Admin user already exists.")
    except Exception as e:
        print(f"Error creating admin user: {e}")
        session.rollback()
    finally:
        session.close()

if __name__ == '__main__':
    init_db()