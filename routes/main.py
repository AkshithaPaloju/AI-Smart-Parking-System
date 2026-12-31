from datetime import datetime, timedelta
from functools import wraps
from io import BytesIO
import hmac

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app, send_file
from flask_login import login_required, current_user
from extensions import db
from models import ParkingSlot, Booking

main_bp = Blueprint("main", __name__)


def _booking_duration_hours(booking):
    # Before arrival, start_time/end_time store the requested duration.
    return max(1, round((booking.end_time - booking.start_time).total_seconds() / 3600))


@main_bp.route("/")
def index():
    total = ParkingSlot.query.count()
    vacant = ParkingSlot.query.filter_by(status="vacant").count()
    return render_template("index.html", total=total, vacant=vacant)


@main_bp.route("/entry")
def entry():
    """Landing page opened by the QR code at the parking entrance."""
    return render_template("entry.html")


@main_bp.route("/entry-qr.png")
def entry_qr():
    try:
        import qrcode
    except ImportError:
        return "QR support is not installed. Run: pip install 'qrcode[pil]'", 503

    base_url = current_app.config.get("PUBLIC_BASE_URL") or request.host_url.rstrip("/")
    target = base_url + url_for("main.entry")
    qr = qrcode.QRCode(box_size=9, border=3)
    qr.add_data(target)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    output = BytesIO()
    image.save(output, format="PNG")
    output.seek(0)
    return send_file(output, mimetype="image/png")


@main_bp.route("/dashboard")
@login_required
def dashboard():
    total = ParkingSlot.query.count()
    vacant = ParkingSlot.query.filter_by(status="vacant").count()
    occupied = ParkingSlot.query.filter_by(status="occupied").count()
    reserved = ParkingSlot.query.filter_by(status="reserved").count()
    my_bookings = Booking.query.filter_by(user_id=current_user.id).count()
    recent_bookings = (Booking.query.filter_by(user_id=current_user.id)
                       .order_by(Booking.created_at.desc()).limit(3).all())
    return render_template(
        "dashboard.html", total=total, vacant=vacant, occupied=occupied,
        reserved=reserved, my_bookings=my_bookings,
        recent_bookings=recent_bookings
    )


@main_bp.route("/find-parking", methods=["GET", "POST"])
@login_required
def find_parking():
    if request.method == "POST":
        slot_id = request.form.get("slot_id", type=int)
        duration = request.form.get("duration", type=int)
        vehicle_number = request.form.get("vehicle_number", "").strip().upper()
        slot = db.session.get(ParkingSlot, slot_id) if slot_id else None

        if not slot:
            flash("Please select a valid parking slot.", "danger")
        elif slot.status != "vacant":
            flash("That slot is no longer available. Please choose another.", "warning")
        elif duration not in (1, 2, 3, 4, 5, 6, 8, 12, 24):
            flash("Please select a valid parking duration.", "danger")
        else:
            now = datetime.utcnow()
            booking = Booking(
                user_id=current_user.id,
                slot_id=slot.id,
                vehicle_number=vehicle_number or current_user.vehicle_number,
                # Requested duration is stored here; the real countdown begins at check-in.
                start_time=now,
                end_time=now + timedelta(hours=duration),
                status="active",
                verified=False
            )
            slot.status = "reserved"
            slot.last_updated = now
            db.session.add(booking)
            db.session.commit()
            flash(f"Slot {slot.slot_number} reserved. Your timer starts when your vehicle arrives and is checked in.", "success")
            return redirect(url_for("main.my_parking"))

    slots = ParkingSlot.query.order_by(ParkingSlot.slot_number).all()
    return render_template("find_parking.html", slots=slots)


@main_bp.route("/my-parking")
@login_required
def my_parking():
    bookings = (Booking.query.filter_by(user_id=current_user.id)
                .order_by(Booking.created_at.desc()).all())
    return render_template("my_parking.html", bookings=bookings, now=datetime.utcnow())


@main_bp.route("/check-in/<int:booking_id>", methods=["POST"])
@login_required
def check_in(booking_id):
    booking = Booking.query.filter_by(id=booking_id, user_id=current_user.id).first_or_404()
    if booking.status != "active" or booking.verified:
        flash("This booking cannot be checked in again.", "warning")
    elif booking.slot.status not in ("reserved", "vacant"):
        flash("The selected slot is currently marked occupied. Please contact parking staff.", "danger")
    else:
        duration = _booking_duration_hours(booking)
        now = datetime.utcnow()
        booking.start_time = now
        booking.end_time = now + timedelta(hours=duration)
        booking.verified = True
        booking.slot.status = "occupied"
        booking.slot.last_updated = now
        db.session.commit()
        flash(f"Vehicle checked in. Your {duration}-hour countdown has started.", "success")
    return redirect(url_for("main.my_parking"))


@main_bp.route("/cancel-booking/<int:booking_id>", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    booking = Booking.query.filter_by(id=booking_id, user_id=current_user.id).first_or_404()
    if booking.status == "active":
        booking.status = "cancelled"
        if booking.slot and booking.slot.status == "reserved":
            booking.slot.status = "vacant"
            booking.slot.last_updated = datetime.utcnow()
        db.session.commit()
        flash("Your booking has been cancelled.", "info")
    return redirect(url_for("main.my_parking"))


@main_bp.route("/api/my-status")
@login_required
def my_status():
    now = datetime.utcnow()
    items = []
    for b in Booking.query.filter_by(user_id=current_user.id, status="active").all():
        remaining = max(0, int((b.end_time - now).total_seconds())) if b.verified else None
        items.append({
            "id": b.id,
            "slot": b.slot.slot_number,
            "verified": bool(b.verified),
            "remaining_seconds": remaining,
            "expired": bool(b.verified and b.end_time <= now),
            "status": b.status
        })
    return jsonify(items=items, vacant=ParkingSlot.query.filter_by(status="vacant").count(),
                   occupied=ParkingSlot.query.filter_by(status="occupied").count(),
                   reserved=ParkingSlot.query.filter_by(status="reserved").count())


@main_bp.route("/api/sensor/update", methods=["POST"])
def sensor_update():
    """Sensor gateway endpoint: JSON {slot_number, status}; status is occupied or vacant."""
    supplied = request.headers.get("X-Sensor-Key", "")
    expected = current_app.config.get("SENSOR_API_KEY", "")
    if not expected or not hmac.compare_digest(supplied, expected):
        return jsonify(error="Unauthorized sensor gateway"), 401

    data = request.get_json(silent=True) or {}
    slot_number = str(data.get("slot_number", "")).strip()
    status = str(data.get("status", "")).strip().lower()
    if status not in ("occupied", "vacant"):
        return jsonify(error="status must be 'occupied' or 'vacant'"), 400
    slot = ParkingSlot.query.filter_by(slot_number=slot_number).first()
    if not slot:
        return jsonify(error="Unknown slot_number"), 404

    now = datetime.utcnow()
    slot.status = status
    slot.last_updated = now
    # A vacancy sensor means the vehicle has left: close the active booking.
    if status == "vacant":
        active = (Booking.query.filter_by(slot_id=slot.id, status="active")
                  .order_by(Booking.created_at.desc()).first())
        if active:
            active.status = "completed"
    db.session.commit()
    return jsonify(ok=True, slot=slot.slot_number, status=slot.status,
                   vacant=ParkingSlot.query.filter_by(status="vacant").count(),
                   occupied=ParkingSlot.query.filter_by(status="occupied").count(),
                   reserved=ParkingSlot.query.filter_by(status="reserved").count())
