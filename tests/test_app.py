import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from app import create_app


class HotelCashbookApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        database = Path(self.temp_dir.name) / "test.db"
        self.app = create_app({"TESTING": True, "DATABASE": str(database), "SECRET_KEY": "test-secret"})
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def login(self, username="admin", password="admin123"):
        response = self.client.post(
            "/api/login",
            json={"username": username, "password": password},
        )
        self.assertEqual(response.status_code, 200, response.get_json())
        return response.get_json()

    def test_role_login_and_manager_only_route(self):
        self.assertEqual(self.client.get("/api/dashboard").status_code, 401)
        manager = self.login()
        self.assertEqual(manager["role_label"], "Manager")
        self.login("kasir", "kasir123")
        self.assertEqual(self.client.get("/api/staff").status_code, 403)

    def test_expense_approval_creates_cash_outflow_once(self):
        self.login("kasir", "kasir123")
        today = date.today().isoformat()
        auto = self.client.post("/api/expenses", json={
            "date": today, "category": "Perlengkapan",
            "description": "Alat tulis", "amount": 500000,
        })
        self.assertEqual(auto.status_code, 201)
        self.assertEqual(auto.get_json()["status"], "Disetujui")
        pending = self.client.post("/api/expenses", json={
            "date": today, "category": "Perbaikan",
            "description": "Perbaikan AC", "amount": 750000,
        })
        self.assertEqual(pending.get_json()["status"], "Menunggu")
        self.assertEqual(len(self.client.get("/api/transactions").get_json()), 1)

        self.client.post("/api/logout")
        self.login()
        approved = self.client.patch(
            f"/api/expenses/{pending.get_json()['id']}",
            json={"decision": "approve"},
        )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(len(self.client.get("/api/transactions").get_json()), 2)
        self.assertEqual(self.client.patch(
            f"/api/expenses/{pending.get_json()['id']}",
            json={"decision": "approve"},
        ).status_code, 404)

    def test_reservation_and_forfeited_deposit_accounting(self):
        self.login("kasir", "kasir123")
        today = date.today()
        reservation = self.client.post("/api/reservations", json={
            "guest_name": "Tamu Demo",
            "source": "Walk-in",
            "room": "101",
            "room_type": "Standard",
            "checkin_date": today.isoformat(),
            "checkout_date": (today + timedelta(days=2)).isoformat(),
        })
        self.assertEqual(reservation.status_code, 201, reservation.get_json())
        self.assertEqual(reservation.get_json()["total_amount"], 700000)
        self.assertTrue(reservation.get_json()["invoice_no"].startswith("PYK-"))
        conflict = self.client.post("/api/reservations", json={
            "guest_name": "Tamu Lain",
            "source": "Walk-in",
            "room": "101",
            "room_type": "Standard",
            "checkin_date": today.isoformat(),
            "checkout_date": (today + timedelta(days=1)).isoformat(),
        })
        self.assertEqual(conflict.status_code, 409)
        deposit = self.client.post("/api/deposits", json={
            "reservation_id": reservation.get_json()["id"],
            "amount": 200000,
            "due_date": (today + timedelta(days=3)).isoformat(),
        })
        self.assertEqual(deposit.status_code, 201)
        self.assertEqual(len(self.client.get("/api/transactions").get_json()), 1)

        self.client.post("/api/logout")
        self.login()
        settled = self.client.patch(
            f"/api/deposits/{deposit.get_json()['id']}",
            json={"action": "forfeit"},
        )
        self.assertEqual(settled.status_code, 200)
        report = self.client.get("/api/reports").get_json()
        self.assertEqual(report["incoming"], 900000)

        cancelled = self.client.post("/api/reservations", json={
            "guest_name": "Tamu Batal",
            "source": "Walk-in",
            "room": "102",
            "room_type": "Standard",
            "checkin_date": today.isoformat(),
            "checkout_date": (today + timedelta(days=1)).isoformat(),
        })
        self.assertEqual(cancelled.status_code, 201)
        self.assertEqual(self.client.patch(
            f"/api/reservations/{cancelled.get_json()['id']}",
            json={"status": "Dibatalkan"},
        ).status_code, 200)
        report = self.client.get("/api/reports").get_json()
        self.assertEqual(report["net"], 900000)

    def test_shift_attendance_and_report_filters(self):
        self.login("kasir", "kasir123")
        shift = self.client.post("/api/shifts/start", json={"shift_type": "Pagi"})
        self.assertEqual(shift.status_code, 201)
        checkin = self.client.post("/api/attendance/checkin", json={
            "signature": "data:image/png;base64,dGVzdA==",
        })
        self.assertEqual(checkin.status_code, 201)
        self.assertEqual(self.client.post("/api/attendance/checkout").status_code, 200)
        today = date.today().isoformat()
        self.client.post("/api/transactions", json={
            "date": today, "kind": "Masuk", "category": "Restoran",
            "description": "Penjualan", "amount": 125000,
        })
        self.assertEqual(self.client.get(f"/api/reports?from={today}&to={today}").get_json()["incoming"], 125000)
        self.assertEqual(self.client.post("/api/shifts/end", json={"handover_notes": "Kas lengkap"}).status_code, 200)

    def test_backup_does_not_export_password_hashes(self):
        self.login()
        backup = self.client.get("/api/backup")
        self.assertEqual(backup.status_code, 200)
        self.assertTrue(backup.get_json()["data"]["users"])
        self.assertNotIn("password_hash", backup.get_json()["data"]["users"][0])


if __name__ == "__main__":
    unittest.main()