from app import app
from extensions import db
from models import User

ADMIN_EMAIL = "admin@parking.com"
ADMIN_PASSWORD = "admin123"   # change this later!

with app.app_context():
    existing = User.query.filter_by(email=ADMIN_EMAIL).first()
    if existing:
        print("Admin already exists. Nothing changed.")
    else:
        admin = User(name="Administrator", email=ADMIN_EMAIL, is_admin=True)
        admin.set_password(ADMIN_PASSWORD)
        db.session.add(admin)
        db.session.commit()
        print("Admin created:", ADMIN_EMAIL, "/", ADMIN_PASSWORD)
