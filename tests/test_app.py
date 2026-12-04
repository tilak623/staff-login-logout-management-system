from pathlib import Path
import tempfile
import unittest

from app import Attendance, Staff, create_app, db


class StaffAttendanceTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SECRET_KEY": "test-secret",
            "ADMIN_PASSWORD": "admin123",
        })
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def test_admin_login_creates_attendance_and_logout_closes_it(self):
        response = self.client.post("/", data={
            "employee_id": "ADMIN001",
            "password": "admin123",
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        with self.app.app_context():
            staff = Staff.query.filter_by(employee_id="ADMIN001").one()
            record = Attendance.query.filter_by(staff_id=staff.id, logout_at=None).one()
            self.assertIsNotNone(record)

        response = self.client.post("/logout", follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        with self.app.app_context():
            staff = Staff.query.filter_by(employee_id="ADMIN001").one()
            record = Attendance.query.filter_by(staff_id=staff.id).first()
            self.assertIsNotNone(record.logout_at)

    def test_invalid_login_does_not_create_session(self):
        response = self.client.post("/", data={
            "employee_id": "ADMIN001",
            "password": "wrong",
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        with self.client.session_transaction() as session:
            self.assertNotIn("staff_id", session)

    def test_existing_admin_password_is_synchronized_from_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "staff.db"
            database_uri = "sqlite:///" + database_path.as_posix()
            config = {
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": database_uri,
                "SECRET_KEY": "test-secret",
                "ADMIN_PASSWORD": "original-password",
            }
            original_app = create_app(config)
            with original_app.app_context():
                admin = Staff.query.filter_by(employee_id="ADMIN001").one()
                admin.set_password("stale-password")
                db.session.commit()

            updated_config = {**config, "ADMIN_PASSWORD": "current-password"}
            updated_app = create_app(updated_config)
            with updated_app.app_context():
                admin = Staff.query.filter_by(employee_id="ADMIN001").one()
                self.assertTrue(admin.check_password("current-password"))
                self.assertFalse(admin.check_password("stale-password"))

            with updated_app.test_client() as client:
                response = client.post("/", data={
                    "employee_id": "ADMIN001",
                    "password": "current-password",
                })
                self.assertEqual(response.status_code, 302)

            with updated_app.app_context():
                db.session.remove()
                db.engine.dispose()
            with original_app.app_context():
                db.session.remove()
                db.engine.dispose()

    def test_admin_can_add_staff(self):
        self.client.post("/", data={
            "employee_id": "ADMIN001",
            "password": "admin123",
        })
        response = self.client.post("/admin/staff", data={
            "name": "Jamie Lee",
            "employee_id": "EMP100",
            "department": "Operations",
            "password": "password123",
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        with self.app.app_context():
            self.assertIsNotNone(Staff.query.filter_by(employee_id="EMP100").first())

    def test_signup_creates_staff_account_pending_admin_approval(self):
        response = self.client.post("/signup", data={
            "name": "Jamie Lee",
            "employee_id": "emp200",
            "department": "Operations",
            "password": "securepass123",
            "password_confirmation": "securepass123",
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"must approve your account", response.data)

        with self.app.app_context():
            staff = Staff.query.filter_by(employee_id="EMP200").one()
            self.assertFalse(staff.is_active)
            self.assertEqual(staff.role, "staff")
            self.assertEqual(staff.attendance, [])

    def test_pending_staff_cannot_sign_in_until_approved(self):
        with self.app.app_context():
            staff = Staff(
                name="Jamie Lee",
                employee_id="EMP201",
                department="Operations",
                is_active=False,
            )
            staff.set_password("securepass123")
            db.session.add(staff)
            db.session.commit()

        response = self.client.post("/", data={
            "employee_id": "EMP201",
            "password": "securepass123",
        }, follow_redirects=True)
        self.assertIn(b"awaiting administrator approval", response.data)
        with self.client.session_transaction() as session:
            self.assertNotIn("staff_id", session)

    def test_signup_rejects_mismatched_passwords(self):
        response = self.client.post("/signup", data={
            "name": "Jamie Lee",
            "employee_id": "EMP202",
            "department": "Operations",
            "password": "securepass123",
            "password_confirmation": "different123",
        }, follow_redirects=True)
        self.assertIn(b"passwords do not match", response.data)
        with self.app.app_context():
            self.assertIsNone(Staff.query.filter_by(employee_id="EMP202").first())

    def test_admin_can_approve_signup(self):
        with self.app.app_context():
            pending = Staff(
                name="Jamie Lee",
                employee_id="EMP203",
                department="Operations",
                is_active=False,
            )
            pending.set_password("securepass123")
            db.session.add(pending)
            db.session.commit()
            pending_id = pending.id

        self.client.post("/", data={
            "employee_id": "ADMIN001",
            "password": "admin123",
        })
        response = self.client.post(
            f"/admin/staff/{pending_id}/toggle",
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        with self.app.app_context():
            self.assertTrue(db.session.get(Staff, pending_id).is_active)


if __name__ == "__main__":
    unittest.main()
