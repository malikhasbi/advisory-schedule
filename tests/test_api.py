import os
import sys
import unittest
import tempfile

sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")),
)

TEST_DIR = tempfile.TemporaryDirectory()
os.environ["DB_PATH"] = os.path.join(TEST_DIR.name, "test.db")
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["STUDENT_EMAIL"] = "student@test.local"
os.environ["STUDENT_PASSWORD"] = "StudentTest123!"
os.environ["STUDENT_NAME"] = "Mahasiswa Uji"
os.environ["STUDENT_NIM"] = "1234567890"
os.environ["LECTURER_EMAIL"] = "lecturer@test.local"
os.environ["LECTURER_PASSWORD"] = "LecturerTest123!"
os.environ["LECTURER_NAME"] = "Dosen Uji"

from app import app, init_db  # noqa: E402


class AppointmentApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config.update(
            TESTING=True,
            WTF_CSRF_ENABLED=False,
        )
        init_db()

    def setUp(self):
        self.client = app.test_client()

        from app import db

        with app.app_context(), db() as conn:
            conn.execute("DELETE FROM feedback_history")
            conn.execute("DELETE FROM appointments")

    def login(self, role="student"):
        lecturer = role == "lecturer"

        response = self.client.post(
            "/login",
            json={
                "email": ("lecturer@test.local" if lecturer else "student@test.local"),
                "password": ("LecturerTest123!" if lecturer else "StudentTest123!"),
            },
        )

        self.assertEqual(response.status_code, 200)

    def payload(self):
        from datetime import date, timedelta

        return {
            "supervisor_name": "Dosen Uji",
            "chapter": "Bab 1",
            "requested_date": (date.today() + timedelta(days=7)).isoformat(),
            "requested_time": "10:30",
            "draft_url": "https://example.com/draft",
            "notes": "Konsultasi rumusan masalah",
        }

    # =====================================================
    # AUTHENTICATION TESTS
    # =====================================================

    def test_auth_required(self):
        response = self.client.get("/appointments")
        self.assertEqual(response.status_code, 401)

    # =====================================================
    # APPOINTMENT CRUD TESTS
    # =====================================================

    def test_student_create_and_list(self):
        self.login()

        created = self.client.post(
            "/appointments",
            json=self.payload(),
        )

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json["appointment"]["status"], "pending")

        response = self.client.get("/appointments")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["count"], 1)
        self.assertEqual(len(response.json["appointments"]), 1)
        self.assertEqual(
            response.json["appointments"][0]["student_nim"],
            "1234567890",
        )

    def test_invalid_draft_url_rejected(self):
        self.login()

        payload = self.payload()
        payload["draft_url"] = "javascript:alert(1)"

        response = self.client.post(
            "/appointments",
            json=payload,
        )

        self.assertEqual(response.status_code, 400)

    def test_delete_pending_appointment(self):
        self.login()

        created = self.client.post(
            "/appointments",
            json=self.payload(),
        )

        appointment_id = created.json["appointment"]["id"]

        response = self.client.delete(f"/appointments/{appointment_id}")

        self.assertEqual(response.status_code, 200)

    def test_student_cannot_delete_responded_appointment(self):
        self.login()

        created = self.client.post(
            "/appointments",
            json=self.payload(),
        )

        appointment_id = created.json["appointment"]["id"]

        self.client.post("/logout", json={})
        self.login("lecturer")

        self.client.put(
            f"/appointments/{appointment_id}/feedback",
            json={
                "decision": "approved",
                "feedback": "Jadwal disetujui.",
            },
        )

        self.client.post("/logout", json={})
        self.login()

        response = self.client.delete(f"/appointments/{appointment_id}")

        self.assertEqual(response.status_code, 409)

    def test_student_cannot_delete_another_students_appointment(self):
        self.login()

        created = self.client.post(
            "/appointments",
            json=self.payload(),
        )

        appointment_id = created.json["appointment"]["id"]

        from app import db

        with app.app_context(), db() as conn:
            conn.execute(
                """
                UPDATE appointments
                SET student_email=?
                WHERE id=?
                """,
                ("other-student@test.local", appointment_id),
            )

        response = self.client.delete(f"/appointments/{appointment_id}")

        self.assertEqual(response.status_code, 403)

    # =====================================================
    # PUT FEEDBACK TESTS
    # =====================================================

    def test_lecturer_feedback_and_history(self):
        self.login()

        created = self.client.post(
            "/appointments",
            json=self.payload(),
        )

        appointment_id = created.json["appointment"]["id"]

        self.client.post("/logout", json={})
        self.login("lecturer")

        response = self.client.put(
            f"/appointments/{appointment_id}/feedback",
            json={
                "decision": "revision_requested",
                "feedback": "Perjelas rumusan masalah.",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json["appointment"]["status"],
            "revision_requested",
        )

        self.assertEqual(
            len(response.json["appointment"]["feedback_history"]),
            1,
        )

    def test_invalid_feedback_decision_rejected(self):
        # Buat appointment sebagai mahasiswa
        self.login("student")

        created = self.client.post(
            "/appointments",
            json=self.payload(),
        )

        self.assertEqual(created.status_code, 201)
        appointment_id = created.json["appointment"]["id"]

        # Beralih ke akun dosen
        self.client.post("/logout", json={})
        self.login("lecturer")

        response = self.client.put(
            f"/appointments/{appointment_id}/feedback",
            json={
                "decision": "rejected",
                "feedback": "Tidak disetujui.",
            },
        )

        self.assertEqual(response.status_code, 400)

    def test_revision_feedback_required(self):
        # Buat appointment sebagai mahasiswa
        self.login("student")

        created = self.client.post(
            "/appointments",
            json=self.payload(),
        )

        self.assertEqual(created.status_code, 201)
        appointment_id = created.json["appointment"]["id"]

        # Beralih ke akun dosen
        self.client.post("/logout", json={})
        self.login("lecturer")

        response = self.client.put(
            f"/appointments/{appointment_id}/feedback",
            json={
                "decision": "revision_requested",
                "feedback": "",
            },
        )

        self.assertEqual(response.status_code, 400)

    def test_unknown_appointment(self):
        self.login("lecturer")

        response = self.client.put(
            "/appointments/99999/feedback",
            json={
                "decision": "approved",
                "feedback": "OK",
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_student_cannot_send_feedback(self):
        self.login()

        response = self.client.put(
            "/appointments/1/feedback",
            json={
                "decision": "approved",
            },
        )

        self.assertEqual(response.status_code, 403)

    # =====================================================
    # PATCH FEEDBACK TESTS
    # =====================================================

    def test_patch_feedback_only_preserves_decision(self):
        self.login()

        created = self.client.post(
            "/appointments",
            json=self.payload(),
        )

        appointment_id = created.json["appointment"]["id"]

        self.client.post("/logout", json={})
        self.login("lecturer")

        approved = self.client.put(
            f"/appointments/{appointment_id}/feedback",
            json={
                "decision": "approved",
                "feedback": "Jadwal disetujui.",
            },
        )

        self.assertEqual(approved.status_code, 200)

        response = self.client.patch(
            f"/appointments/{appointment_id}/feedback",
            json={
                "feedback": "Tambahkan referensi jurnal.",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json["appointment"]["status"],
            "approved",
        )

        self.assertEqual(
            response.json["appointment"]["feedback"],
            "Tambahkan referensi jurnal.",
        )

        self.assertEqual(
            len(response.json["appointment"]["feedback_history"]),
            2,
        )

    def test_patch_decision_only_preserves_feedback(self):
        self.login()

        created = self.client.post(
            "/appointments",
            json=self.payload(),
        )

        appointment_id = created.json["appointment"]["id"]

        self.client.post("/logout", json={})
        self.login("lecturer")

        self.client.put(
            f"/appointments/{appointment_id}/feedback",
            json={
                "decision": "revision_requested",
                "feedback": "Perjelas rumusan masalah.",
            },
        )

        response = self.client.patch(
            f"/appointments/{appointment_id}/feedback",
            json={
                "decision": "approved",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json["appointment"]["status"],
            "approved",
        )

        self.assertEqual(
            response.json["appointment"]["feedback"],
            "Perjelas rumusan masalah.",
        )

    def test_patch_empty_body_rejected(self):
        self.login("lecturer")

        response = self.client.patch(
            "/appointments/1/feedback",
            json={},
        )

        self.assertEqual(response.status_code, 400)

    def test_patch_invalid_decision_rejected(self):
        self.login()

        created = self.client.post(
            "/appointments",
            json=self.payload(),
        )

        appointment_id = created.json["appointment"]["id"]

        self.client.post("/logout", json={})
        self.login("lecturer")

        response = self.client.patch(
            f"/appointments/{appointment_id}/feedback",
            json={
                "decision": "rejected",
            },
        )

        self.assertEqual(response.status_code, 400)

    def test_patch_student_forbidden(self):
        self.login()

        response = self.client.patch(
            "/appointments/1/feedback",
            json={
                "feedback": "Catatan baru.",
            },
        )

        self.assertEqual(response.status_code, 403)

    def test_patch_unknown_appointment(self):
        self.login("lecturer")

        response = self.client.patch(
            "/appointments/99999/feedback",
            json={
                "decision": "approved",
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_patch_revision_requires_feedback(self):
        self.login()

        created = self.client.post(
            "/appointments",
            json=self.payload(),
        )

        appointment_id = created.json["appointment"]["id"]

        self.client.post("/logout", json={})
        self.login("lecturer")

        response = self.client.patch(
            f"/appointments/{appointment_id}/feedback",
            json={
                "decision": "revision_requested",
            },
        )

        self.assertEqual(response.status_code, 400)

    def test_patch_feedback_only_rejected_when_pending(self):
        self.login("student")

        created = self.client.post(
            "/appointments",
            json=self.payload(),
        )

        self.assertEqual(created.status_code, 201)
        appointment_id = created.json["appointment"]["id"]

        self.client.post("/logout", json={})
        self.login("lecturer")

        response = self.client.patch(
            f"/appointments/{appointment_id}/feedback",
            json={
                "feedback": "Catatan dosen.",
            },
        )

        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
