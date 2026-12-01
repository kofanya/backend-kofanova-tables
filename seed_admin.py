import os
from dotenv import load_dotenv
from sqlalchemy import or_
from database import SessionLocal
from models import User
from security import hash_password

load_dotenv()

def seed_admin():
    db = SessionLocal()

    admin_username = os.getenv("ADMIN_USERNAME")
    admin_password = os.getenv("ADMIN_PASSWORD")
    admin_email = os.getenv("ADMIN_EMAIL", "admin@example.com")

    if admin_username and admin_password:
        existing_admin = db.query(User).filter(
            or_(
                User.username == admin_username,
                User.email == admin_email,
            )
        ).first()

        if not existing_admin:
            admin = User(
                username=admin_username,
                email=admin_email,
                hashed_password=hash_password(admin_password),
                role="admin",
            )
            db.add(admin)
            db.commit()
            print("Администратор создан")
        else:
            print("Администратор уже существует")

    db.close()

if __name__ == "__main__":
    seed_admin()