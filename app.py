from flask import Flask
from config import Config
from extensions import db, login_manager


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)

    from routes.main import main_bp
    from routes.auth import auth_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)

    with app.app_context():
        import models  # noqa: F401  (makes sure tables are known)
        db.create_all()

        # Add sample slots only for a brand-new/empty parking_slots table.
        from models import ParkingSlot
        if ParkingSlot.query.count() == 0:
            demo_slots = [
                ParkingSlot(slot_number=f"A{i:02d}", location="Main Lot", slot_type="Car", status="vacant")
                for i in range(1, 9)
            ]
            demo_slots += [
                ParkingSlot(slot_number=f"B{i:02d}", location="Two-Wheeler Zone", slot_type="Bike", status="vacant")
                for i in range(1, 5)
            ]
            db.session.add_all(demo_slots)
            db.session.commit()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
