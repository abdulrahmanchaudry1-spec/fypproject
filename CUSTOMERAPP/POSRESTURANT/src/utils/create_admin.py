# src/utils/create_admin.py

import os
import sys
from models import SessionLocal, User, UserRoleEnum
from werkzeug.security import generate_password_hash

def create_admin(username, email, first_name, last_name, password):
    session = SessionLocal()
    try:
        existing_user = session.query(User).filter((User.username == username) | (User.email == email)).first()
        if existing_user:
            print(f"User with username '{username}' or email '{email}' already exists.")
            return
        admin_user = User(
            username=username,
            email=email,
            first_name=first_name,
            last_name=last_name,
            role=UserRoleEnum.admin
        )
        admin_user.set_password(password)
        session.add(admin_user)
        session.commit()
        print(f"Admin user '{username}' created successfully.")
    except Exception as e:
        session.rollback()
        print(f"An error occurred: {e}")
    finally:
        session.close()

if __name__ == "__main__":
    if len(sys.argv) != 6:
        print("Usage: python create_admin.py <username> <email> <first_name> <last_name> <password>")
    else:
        _, username, email, first_name, last_name, password = sys.argv
        create_admin(username, email, first_name, last_name, password)


