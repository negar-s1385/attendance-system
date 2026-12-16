from dotenv import load_dotenv
import os

from app import create_app
from app.models import Audit, User, db

load_dotenv()

app = create_app()

with app.app_context():
    db.create_all()

    password = os.getenv("INITIAL_ADMIN_PASSWORD", "")
    username = "manager"

    if 10 <= len(password) <= 128:
        existing = User.query.filter_by(username=username).first()

        if not existing:
            user = User(username=username, admin=True)
            user.reset(password)
            db.session.add(user)
            db.session.flush()
            db.session.add(
                Audit(actor=user.id, action="ایجاد مدیر", detail=username)
            )
            db.session.commit()


if __name__ == "__main__":
    app.run()
