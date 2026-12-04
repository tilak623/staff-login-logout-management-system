import os
import secrets
from datetime import datetime
from functools import wraps

from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash


db = SQLAlchemy()


class Staff(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    employee_id = db.Column(db.String(30), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    department = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="staff")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    attendance = db.relationship("Attendance", backref="staff", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    staff_id = db.Column(db.Integer, db.ForeignKey("staff.id"), nullable=False)
    login_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    logout_at = db.Column(db.DateTime)

    @property
    def duration(self):
        end = self.logout_at or datetime.utcnow()
        seconds = max(0, int((end - self.login_at).total_seconds()))
        hours, remainder = divmod(seconds, 3600)
        minutes = remainder // 60
        return f"{hours}h {minutes}m"


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
        ADMIN_PASSWORD=os.getenv("ADMIN_PASSWORD"),
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///staff_attendance.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    with app.app_context():
        db.create_all()
        admin_password = app.config["ADMIN_PASSWORD"]
        if admin_password:
            admin = Staff.query.filter_by(employee_id="ADMIN001").first()
            if not admin:
                admin = Staff(
                    name="System Administrator",
                    employee_id="ADMIN001",
                    department="Administration",
                    role="admin",
                )
                admin.set_password(admin_password)
                db.session.add(admin)
                db.session.commit()
            elif admin.role == "admin" and not admin.check_password(admin_password):
                admin.set_password(admin_password)
                db.session.commit()

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "staff_id" not in session:
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("login"))
            return view(*args, **kwargs)

        return wrapped

    def admin_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            staff = db.session.get(Staff, session.get("staff_id"))
            if not staff or staff.role != "admin":
                flash("Administrator access required.", "danger")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)

        return wrapped

    @app.route("/", methods=["GET", "POST"])
    def login():
        if "staff_id" in session:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            employee_id = request.form.get("employee_id", "").strip()
            password = request.form.get("password", "")
            staff = Staff.query.filter_by(employee_id=employee_id).first()

            if not staff or not staff.is_active or not staff.check_password(password):
                if staff and not staff.is_active and staff.check_password(password):
                    flash("Your account is awaiting administrator approval.", "warning")
                else:
                    flash("Invalid Employee ID or password.", "danger")
                return render_template("login.html")

            session.clear()
            session["staff_id"] = staff.id
            session["staff_name"] = staff.name

            open_record = Attendance.query.filter_by(
                staff_id=staff.id, logout_at=None
            ).first()
            if not open_record:
                db.session.add(Attendance(staff_id=staff.id))
                db.session.commit()

            flash(f"Welcome, {staff.name}!", "success")
            return redirect(url_for("dashboard"))

        return render_template("login.html")

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        if "staff_id" in session:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            employee_id = request.form.get("employee_id", "").strip().upper()
            department = request.form.get("department", "").strip()
            password = request.form.get("password", "")
            password_confirmation = request.form.get("password_confirmation", "")

            if not all([name, employee_id, department, password]):
                flash("Please complete every field.", "danger")
            elif len(name) > 100 or len(employee_id) > 30 or len(department) > 100:
                flash("One or more fields exceed the allowed length.", "danger")
            elif len(password) < 8 or len(password) > 128:
                flash("Choose a password between 8 and 128 characters.", "danger")
            elif password != password_confirmation:
                flash("The passwords do not match.", "danger")
            elif Staff.query.filter_by(employee_id=employee_id).first():
                flash("That Employee ID is already registered.", "danger")
            else:
                new_staff = Staff(
                    name=name,
                    employee_id=employee_id,
                    department=department,
                    is_active=False,
                )
                new_staff.set_password(password)
                db.session.add(new_staff)
                try:
                    db.session.commit()
                except IntegrityError:
                    db.session.rollback()
                    flash("That Employee ID is already registered.", "danger")
                else:
                    flash(
                        "Your request was submitted. An administrator must approve your account before you can sign in.",
                        "success",
                    )
                    return redirect(url_for("login"))

            return render_template("login.html", active_tab="signup")

        return render_template("login.html", active_tab="signup")

    @app.route("/dashboard")
    @login_required
    def dashboard():
        staff = db.session.get(Staff, session["staff_id"])
        open_record = Attendance.query.filter_by(
            staff_id=staff.id, logout_at=None
        ).order_by(Attendance.login_at.desc()).first()
        records = Attendance.query.filter_by(staff_id=staff.id).order_by(
            Attendance.login_at.desc()
        ).limit(10).all()
        return render_template(
            "dashboard.html",
            staff=staff,
            open_record=open_record,
            records=records,
        )

    @app.route("/logout", methods=["POST"])
    @login_required
    def logout():
        staff_id = session["staff_id"]
        open_record = Attendance.query.filter_by(
            staff_id=staff_id, logout_at=None
        ).first()
        if open_record:
            open_record.logout_at = datetime.utcnow()
            db.session.commit()

        session.clear()
        flash("You have been signed out successfully.", "success")
        return redirect(url_for("login"))

    @app.route("/admin")
    @login_required
    @admin_required
    def admin():
        staff = Staff.query.order_by(Staff.name).all()
        records = Attendance.query.order_by(Attendance.login_at.desc()).limit(100).all()
        active_count = Attendance.query.filter_by(logout_at=None).count()
        return render_template(
            "admin.html",
            staff_members=staff,
            records=records,
            active_count=active_count,
        )

    @app.route("/admin/staff", methods=["POST"])
    @login_required
    @admin_required
    def add_staff():
        name = request.form.get("name", "").strip()
        employee_id = request.form.get("employee_id", "").strip().upper()
        department = request.form.get("department", "").strip()
        password = request.form.get("password", "")

        if not all([name, employee_id, department, password]):
            flash("All staff fields are required.", "danger")
        elif Staff.query.filter_by(employee_id=employee_id).first():
            flash("Employee ID already exists.", "danger")
        else:
            new_staff = Staff(name=name, employee_id=employee_id, department=department)
            new_staff.set_password(password)
            db.session.add(new_staff)
            db.session.commit()
            flash(f"{name} was added successfully.", "success")
        return redirect(url_for("admin"))

    @app.route("/admin/staff/<int:staff_id>/toggle", methods=["POST"])
    @login_required
    @admin_required
    def toggle_staff(staff_id):
        staff = db.session.get(Staff, staff_id)
        if staff and staff.role != "admin":
            staff.is_active = not staff.is_active
            db.session.commit()
            flash(f"{staff.name} is now {'active' if staff.is_active else 'inactive'}.", "success")
        return redirect(url_for("admin"))

    @app.route("/health")
    def health():
        return {"status": "ok"}

    @app.context_processor
    def inject_now():
        return {"now": datetime.utcnow()}

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
