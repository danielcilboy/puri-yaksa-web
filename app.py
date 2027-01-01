import os
import secrets
import sqlite3
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from pathlib import Path

from flask import Flask, g, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE = BASE_DIR / "instance" / "puri_yaksa.db"
EXPENSE_AUTO_APPROVAL_LIMIT = 500_000


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_app(test_config=None):
    app = Flask(__name__, static_folder=None)
    app.config.update(
        SECRET_KEY=os.environ.get("PURIAKSA_SECRET_KEY") or secrets.token_hex(32),
        DATABASE=str(DEFAULT_DATABASE),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("PURIAKSA_COOKIE_SECURE") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
    )
    if test_config:
        app.config.update(test_config)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)

    @app.teardown_appcontext
    def close_db(_error=None):
        conn = g.pop("db", None)
        if conn is not None:
            if _error is None:
                conn.commit()
            else:
                conn.rollback()
            conn.close()

    with app.app_context():
        init_db()

    def api_error(message, status=400):
        return jsonify({"error": message}), status

    def require_roles(*roles):
        def decorate(fn):
            @wraps(fn)
            def wrapped(*args, **kwargs):
                user = current_user()
                if not user:
                    return api_error("Silakan masuk terlebih dahulu.", 401)
                if roles and user["role"] not in roles:
                    return api_error("Anda tidak memiliki izin untuk tindakan ini.", 403)
                return fn(*args, **kwargs)

            return wrapped

        return decorate

    def read_json():
        body = request.get_json(silent=True)
        return body if isinstance(body, dict) else {}

    def log_action(conn, username, action):
        conn.execute(
            "INSERT INTO activity_log (created_at, username, action) VALUES (?, ?, ?)",
            (now_iso(), username, action),
        )

    def create_transaction(conn, *, when, kind, category, description, amount,
                           username, shift_id=None, source_type=None, source_id=None):
        existing = None
        if source_type and source_id:
            existing = conn.execute(
                "SELECT id FROM transactions WHERE source_type=? AND source_id=?",
                (source_type, source_id),
            ).fetchone()
        if existing:
            return existing["id"]
        cursor = conn.execute(
            """INSERT INTO transactions
               (transaction_date, kind, category, description, amount, source_type,
                source_id, created_by, shift_id, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (when, kind, category, description, amount, source_type, source_id,
             username, shift_id, now_iso()),
        )
        return cursor.lastrowid

    @app.get("/")
    def index():
        return send_from_directory(BASE_DIR, "index.html")

    @app.get("/app.js")
    def javascript():
        return send_from_directory(BASE_DIR, "app.js")

    @app.get("/style.css")
    def stylesheet():
        return send_from_directory(BASE_DIR, "style.css")

    @app.post("/api/login")
    def login():
        body = read_json()
        username = str(body.get("username", "")).strip()
        password = str(body.get("password", ""))
        user = get_db().execute(
            "SELECT username, password_hash, role, display_name, active FROM users WHERE username=?",
            (username,),
        ).fetchone()
        if not user or not user["active"] or not check_password_hash(user["password_hash"], password):
            return api_error("Nama pengguna atau kata sandi salah.", 401)
        session.clear()
        session["username"] = user["username"]
        session.permanent = True
        log_action(get_db(), username, "Masuk ke sistem")
        return jsonify(user_payload(user))

    @app.post("/api/logout")
    @require_roles()
    def logout():
        username = session["username"]
        log_action(get_db(), username, "Keluar dari sistem")
        session.clear()
        return jsonify({"ok": True})

    @app.get("/api/me")
    def me():
        user = current_user()
        return jsonify(user_payload(user) if user else None)

    @app.get("/api/dashboard")
    @require_roles()
    def dashboard():
        conn = get_db()
        today = date.today().isoformat()
        month = today[:7]
        totals = conn.execute(
            """SELECT
                 COALESCE(SUM(CASE WHEN kind='Masuk' THEN amount ELSE 0 END), 0) AS incoming,
                 COALESCE(SUM(CASE WHEN kind='Keluar' THEN amount ELSE 0 END), 0) AS outgoing
               FROM transactions"""
        ).fetchone()
        active_shift = conn.execute(
            """SELECT id, shift_type, started_at FROM shifts
               WHERE username=? AND ended_at IS NULL ORDER BY id DESC LIMIT 1""",
            (session["username"],),
        ).fetchone()
        pending = conn.execute(
            "SELECT COUNT(*) AS count FROM expenses WHERE status='Menunggu'"
        ).fetchone()["count"]
        occupied = conn.execute(
            """SELECT COUNT(*) AS count FROM reservations
               WHERE status IN ('Dipesan', 'Check-in') AND checkin_date<=? AND checkout_date>?""",
            (today, today),
        ).fetchone()["count"]
        due = conn.execute(
            """SELECT COUNT(*) AS count FROM deposits
               WHERE status='Ditahan' AND due_date<=?""",
            ((date.today() + timedelta(days=7)).isoformat(),),
        ).fetchone()["count"]
        month_total = conn.execute(
            """SELECT COALESCE(SUM(CASE WHEN kind='Masuk' THEN amount ELSE -amount END), 0) AS total
               FROM transactions WHERE substr(transaction_date, 1, 7)=?""",
            (month,),
        ).fetchone()["total"]
        return jsonify({
            "balance": totals["incoming"] - totals["outgoing"],
            "month_net": month_total,
            "pending_expenses": pending,
            "occupied_rooms": occupied,
            "deposits_due": due,
            "active_shift": dict(active_shift) if active_shift else None,
            "role": current_user()["role"],
        })

    @app.get("/api/transactions")
    @require_roles()
    def transactions():
        start, end = request.args.get("from", ""), request.args.get("to", "")
        query = """SELECT t.*, u.display_name AS staff_name
                   FROM transactions t LEFT JOIN users u ON u.username=t.created_by
                   WHERE (?='' OR t.transaction_date>=?) AND (?='' OR t.transaction_date<=?)
                   ORDER BY t.transaction_date DESC, t.id DESC"""
        rows = get_db().execute(query, (start, start, end, end)).fetchall()
        return jsonify([dict(row) for row in rows])

    @app.post("/api/transactions")
    @require_roles("Kasir", "Admin")
    def add_transaction():
        body = read_json()
        kind = body.get("kind")
        category = str(body.get("category", "")).strip()
        description = str(body.get("description", "")).strip()
        when = str(body.get("date", ""))
        amount = parse_amount(body.get("amount"))
        if kind not in ("Masuk", "Keluar") or not category or not description or not valid_date(when) or amount is None:
            return api_error("Lengkapi transaksi dengan tanggal, jenis, kategori, keterangan, dan nominal positif.")
        conn = get_db()
        shift = active_shift(conn, session["username"])
        with conn:
            cursor = conn.execute(
                """INSERT INTO transactions
                   (transaction_date, kind, category, description, amount, created_by, shift_id, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (when, kind, category, description, amount, session["username"],
                 shift["id"] if shift else None, now_iso()),
            )
            log_action(conn, session["username"], f"Mencatat kas {kind.lower()}: {description}")
        return jsonify({"id": cursor.lastrowid}), 201

    @app.delete("/api/transactions/<int:transaction_id>")
    @require_roles("Admin")
    def delete_transaction(transaction_id):
        conn = get_db()
        with conn:
            cursor = conn.execute("DELETE FROM transactions WHERE id=? AND source_type IS NULL", (transaction_id,))
            if cursor.rowcount == 0:
                return api_error("Transaksi tidak ditemukan atau berasal dari modul lain.", 404)
            log_action(conn, session["username"], f"Menghapus transaksi #{transaction_id}")
        return jsonify({"ok": True})

    @app.get("/api/categories")
    @require_roles()
    def categories():
        rows = get_db().execute("SELECT name FROM categories ORDER BY name").fetchall()
        return jsonify([row["name"] for row in rows])

    @app.post("/api/categories")
    @require_roles("Admin")
    def add_category():
        name = str(read_json().get("name", "")).strip()
        if not name:
            return api_error("Nama kategori wajib diisi.")
        try:
            get_db().execute("INSERT INTO categories (name) VALUES (?)", (name,))
            log_action(get_db(), session["username"], f"Menambahkan kategori {name}")
        except sqlite3.IntegrityError:
            return api_error("Kategori sudah tersedia.")
        return jsonify({"name": name}), 201

    @app.get("/api/expenses")
    @require_roles()
    def expenses():
        rows = get_db().execute(
            """SELECT e.*, u.display_name AS staff_name FROM expenses e
               LEFT JOIN users u ON u.username=e.created_by ORDER BY e.id DESC"""
        ).fetchall()
        return jsonify([dict(row) for row in rows])

    @app.post("/api/expenses")
    @require_roles("Kasir", "Admin")
    def add_expense():
        body = read_json()
        amount = parse_amount(body.get("amount"))
        category = str(body.get("category", "")).strip()
        description = str(body.get("description", "")).strip()
        when = str(body.get("date", ""))
        if amount is None or not category or not description or not valid_date(when):
            return api_error("Lengkapi pengeluaran dengan tanggal, kategori, keterangan, dan nominal positif.")
        status = "Disetujui" if amount <= EXPENSE_AUTO_APPROVAL_LIMIT else "Menunggu"
        conn = get_db()
        shift = active_shift(conn, session["username"])
        with conn:
            cursor = conn.execute(
                """INSERT INTO expenses
                   (expense_date, category, description, amount, status, created_by, shift_id, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (when, category, description, amount, status, session["username"],
                 shift["id"] if shift else None, now_iso()),
            )
            expense_id = cursor.lastrowid
            if status == "Disetujui":
                create_transaction(
                    conn, when=when, kind="Keluar", category=category, description=description,
                    amount=amount, username=session["username"],
                    shift_id=shift["id"] if shift else None,
                    source_type="expense", source_id=expense_id,
                )
            log_action(conn, session["username"], f"Mencatat pengeluaran: {description} ({status})")
        return jsonify({"id": expense_id, "status": status}), 201

    @app.patch("/api/expenses/<int:expense_id>")
    @require_roles("Admin")
    def decide_expense(expense_id):
        body = read_json()
        decision = body.get("decision")
        reason = str(body.get("reason", "")).strip()
        if decision not in ("approve", "reject") or (decision == "reject" and not reason):
            return api_error("Pilih setujui/tolak; alasan wajib untuk penolakan.")
        conn = get_db()
        expense = conn.execute("SELECT * FROM expenses WHERE id=?", (expense_id,)).fetchone()
        if not expense or expense["status"] != "Menunggu":
            return api_error("Pengeluaran tidak ditemukan atau sudah diproses.", 404)
        status = "Disetujui" if decision == "approve" else "Ditolak"
        with conn:
            conn.execute(
                "UPDATE expenses SET status=?, decision_reason=?, reviewed_by=?, reviewed_at=? WHERE id=?",
                (status, reason or "Disetujui manager", session["username"], now_iso(), expense_id),
            )
            if decision == "approve":
                create_transaction(
                    conn, when=expense["expense_date"], kind="Keluar", category=expense["category"],
                    description=expense["description"], amount=expense["amount"],
                    username=expense["created_by"], shift_id=expense["shift_id"],
                    source_type="expense", source_id=expense_id,
                )
            log_action(conn, session["username"], f"{status} pengeluaran #{expense_id}")
        return jsonify({"status": status})

    @app.get("/api/reservations")
    @require_roles()
    def reservations():
        rows = get_db().execute(
            """SELECT r.*, u.display_name AS staff_name FROM reservations r
               LEFT JOIN users u ON u.username=r.created_by ORDER BY r.id DESC"""
        ).fetchall()
        return jsonify([dict(row) for row in rows])

    @app.post("/api/reservations")
    @require_roles("Kasir", "Admin")
    def add_reservation():
        body = read_json()
        guest = str(body.get("guest_name", "")).strip()
        source = body.get("source")
        room = str(body.get("room", "")).strip()
        room_type = str(body.get("room_type", "")).strip()
        checkin = str(body.get("checkin_date", ""))
        checkout = str(body.get("checkout_date", ""))
        allowed_sources = ("Walk-in", "Tiket.com", "Booking.com")
        if not guest or not room or not room_type or source not in allowed_sources or not valid_date(checkin) or not valid_date(checkout) or checkout <= checkin:
            return api_error("Data reservasi tidak valid; tanggal check-out harus setelah check-in.")
        conn = get_db()
        conflict = conn.execute(
            """SELECT id FROM reservations WHERE room=? AND status!='Dibatalkan'
               AND checkin_date<? AND checkout_date>? LIMIT 1""",
            (room, checkout, checkin),
        ).fetchone()
        if conflict:
            return api_error("Kamar sudah dipesan pada rentang tanggal tersebut.", 409)
        room_rate = conn.execute(
            "SELECT nightly_rate FROM room_rates WHERE room_type=?", (room_type,)
        ).fetchone()
        rate = room_rate["nightly_rate"] if room_rate else None
        if rate is None:
            return api_error("Tarif kamar belum diatur.")
        nights = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
        amount = rate * nights
        shift = active_shift(conn, session["username"])
        invoice = f"PYK-{date.today():%y%m%d}-{secrets.token_hex(3).upper()}"
        with conn:
            cursor = conn.execute(
                """INSERT INTO reservations
                   (invoice_no, guest_name, source, room, room_type, checkin_date, checkout_date,
                    nightly_rate, total_amount, status, created_by, shift_id, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Dipesan', ?, ?, ?)""",
                (invoice, guest, source, room, room_type, checkin, checkout, rate, amount,
                 session["username"], shift["id"] if shift else None, now_iso()),
            )
            reservation_id = cursor.lastrowid
            create_transaction(
                conn, when=checkin, kind="Masuk", category="Reservasi",
                description=f"{invoice} - {guest}", amount=amount,
                username=session["username"], shift_id=shift["id"] if shift else None,
                source_type="reservation", source_id=reservation_id,
            )
            log_action(conn, session["username"], f"Membuat reservasi {invoice}")
        return jsonify({"id": reservation_id, "invoice_no": invoice, "total_amount": amount}), 201

    @app.patch("/api/reservations/<int:reservation_id>")
    @require_roles("Kasir", "Admin")
    def update_reservation(reservation_id):
        status = read_json().get("status")
        if status not in ("Dipesan", "Check-in", "Check-out", "Dibatalkan"):
            return api_error("Status reservasi tidak valid.")
        conn = get_db()
        reservation = conn.execute(
            "SELECT * FROM reservations WHERE id=?", (reservation_id,)
        ).fetchone()
        if not reservation:
            return api_error("Reservasi tidak ditemukan.", 404)
        if reservation["status"] == "Dibatalkan" and status != "Dibatalkan":
            return api_error("Reservasi yang dibatalkan tidak dapat diaktifkan kembali.", 409)
        with conn:
            conn.execute("UPDATE reservations SET status=? WHERE id=?", (status, reservation_id))
            if status == "Dibatalkan" and reservation["status"] != "Dibatalkan":
                create_transaction(
                    conn, when=date.today().isoformat(), kind="Keluar", category="Pembatalan reservasi",
                    description=f"Pembatalan {reservation['invoice_no']} - {reservation['guest_name']}",
                    amount=reservation["total_amount"], username=session["username"],
                    source_type="reservation_cancel", source_id=reservation_id,
                )
                conn.execute(
                    """UPDATE deposits SET status='Dikembalikan', settled_at=?, settled_by=?
                       WHERE reservation_id=? AND status='Ditahan'""",
                    (now_iso(), session["username"], reservation_id),
                )
            log_action(conn, session["username"], f"Memperbarui reservasi #{reservation_id}: {status}")
        return jsonify({"status": status})

    @app.get("/api/deposits")
    @require_roles()
    def deposits():
        rows = get_db().execute(
            """SELECT d.*, r.invoice_no, r.guest_name AS reservation_guest
               FROM deposits d LEFT JOIN reservations r ON r.id=d.reservation_id
               ORDER BY d.id DESC"""
        ).fetchall()
        return jsonify([dict(row) for row in rows])

    @app.post("/api/deposits")
    @require_roles("Kasir", "Admin")
    def add_deposit():
        body = read_json()
        reservation_id = body.get("reservation_id")
        amount = parse_amount(body.get("amount"))
        due_date = str(body.get("due_date", ""))
        conn = get_db()
        reservation = conn.execute(
            "SELECT id FROM reservations WHERE id=?", (reservation_id,)
        ).fetchone()
        if not reservation or amount is None or not valid_date(due_date):
            return api_error("Pilih reservasi, nominal positif, dan tanggal jatuh tempo.")
        cursor = conn.execute(
            """INSERT INTO deposits (reservation_id, amount, due_date, status, created_by, created_at)
               VALUES (?, ?, ?, 'Ditahan', ?, ?)""",
            (reservation_id, amount, due_date, session["username"], now_iso()),
        )
        log_action(conn, session["username"], f"Mencatat deposit untuk reservasi #{reservation_id}")
        return jsonify({"id": cursor.lastrowid}), 201

    @app.patch("/api/deposits/<int:deposit_id>")
    @require_roles("Admin")
    def settle_deposit(deposit_id):
        action = read_json().get("action")
        statuses = {"refund": "Dikembalikan", "forfeit": "Hangus"}
        if action not in statuses:
            return api_error("Pilih refund atau hanguskan deposit.")
        conn = get_db()
        deposit = conn.execute(
            """SELECT d.*, r.guest_name FROM deposits d
               JOIN reservations r ON r.id=d.reservation_id WHERE d.id=?""",
            (deposit_id,),
        ).fetchone()
        if not deposit or deposit["status"] != "Ditahan":
            return api_error("Deposit tidak ditemukan atau sudah diselesaikan.", 404)
        status = statuses[action]
        with conn:
            conn.execute(
                "UPDATE deposits SET status=?, settled_at=?, settled_by=? WHERE id=?",
                (status, now_iso(), session["username"], deposit_id),
            )
            if action == "forfeit":
                create_transaction(
                    conn, when=date.today().isoformat(), kind="Masuk", category="Deposit hangus",
                    description=f"Deposit reservasi #{deposit['reservation_id']} - {deposit['guest_name']}",
                    amount=deposit["amount"], username=session["username"],
                    source_type="deposit", source_id=deposit_id,
                )
            log_action(conn, session["username"], f"{status} deposit #{deposit_id}")
        return jsonify({"status": status})

    @app.get("/api/shifts")
    @require_roles()
    def shifts():
        rows = get_db().execute(
            """SELECT s.*, u.display_name FROM shifts s JOIN users u ON u.username=s.username
               ORDER BY s.id DESC LIMIT 100"""
        ).fetchall()
        return jsonify([dict(row) for row in rows])

    @app.post("/api/shifts/start")
    @require_roles("Kasir", "Admin")
    def start_shift():
        shift_type = read_json().get("shift_type")
        if shift_type not in ("Pagi", "Siang", "Malam"):
            return api_error("Pilih shift Pagi, Siang, atau Malam.")
        conn = get_db()
        if active_shift(conn, session["username"]):
            return api_error("Anda masih memiliki shift aktif.")
        cursor = conn.execute(
            "INSERT INTO shifts (username, shift_type, started_at) VALUES (?, ?, ?)",
            (session["username"], shift_type, now_iso()),
        )
        log_action(conn, session["username"], f"Memulai shift {shift_type}")
        return jsonify({"id": cursor.lastrowid, "shift_type": shift_type}), 201

    @app.post("/api/shifts/end")
    @require_roles("Kasir", "Admin")
    def end_shift():
        notes = str(read_json().get("handover_notes", "")).strip()
        conn = get_db()
        shift = active_shift(conn, session["username"])
        if not shift:
            return api_error("Tidak ada shift aktif.")
        with conn:
            conn.execute(
                "UPDATE shifts SET ended_at=?, handover_notes=? WHERE id=?",
                (now_iso(), notes, shift["id"]),
            )
            log_action(conn, session["username"], "Mengakhiri shift dan mengirim handover")
        return jsonify({"ok": True})

    @app.get("/api/attendance")
    @require_roles()
    def attendance():
        rows = get_db().execute(
            """SELECT a.*, u.display_name FROM attendance a
               JOIN users u ON u.username=a.username ORDER BY a.attendance_date DESC, a.id DESC"""
        ).fetchall()
        return jsonify([dict(row) for row in rows])

    @app.post("/api/attendance/checkin")
    @require_roles("Kasir", "Admin")
    def attendance_checkin():
        body = read_json()
        signature = str(body.get("signature", "")).strip()
        if len(signature) < 10:
            return api_error("Tanda tangan digital wajib diisi.")
        conn = get_db()
        today = date.today().isoformat()
        exists = conn.execute(
            "SELECT id FROM attendance WHERE username=? AND attendance_date=?",
            (session["username"], today),
        ).fetchone()
        if exists:
            return api_error("Absensi hari ini sudah tercatat.")
        shift = active_shift(conn, session["username"])
        cursor = conn.execute(
            """INSERT INTO attendance (username, attendance_date, checkin_at, signature, shift_id)
               VALUES (?, ?, ?, ?, ?)""",
            (session["username"], today, now_iso(), signature[:100000], shift["id"] if shift else None),
        )
        log_action(conn, session["username"], "Check-in absensi")
        return jsonify({"id": cursor.lastrowid}), 201

    @app.post("/api/attendance/checkout")
    @require_roles("Kasir", "Admin")
    def attendance_checkout():
        conn = get_db()
        today = date.today().isoformat()
        record = conn.execute(
            "SELECT id, checkout_at FROM attendance WHERE username=? AND attendance_date=?",
            (session["username"], today),
        ).fetchone()
        if not record or record["checkout_at"]:
            return api_error("Check-in belum ada atau check-out sudah dilakukan.")
        conn.execute("UPDATE attendance SET checkout_at=? WHERE id=?", (now_iso(), record["id"]))
        log_action(conn, session["username"], "Check-out absensi")
        return jsonify({"ok": True})

    @app.get("/api/staff")
    @require_roles("Admin")
    def staff():
        rows = get_db().execute(
            "SELECT username, display_name, role, shift_type, active, created_at FROM users ORDER BY display_name"
        ).fetchall()
        return jsonify([dict(row) for row in rows])

    @app.post("/api/staff")
    @require_roles("Admin")
    def add_staff():
        body = read_json()
        username = str(body.get("username", "")).strip()
        name = str(body.get("display_name", "")).strip()
        password = str(body.get("password", ""))
        shift_type = body.get("shift_type", "Pagi")
        if not username or not name or len(password) < 8 or shift_type not in ("Pagi", "Siang", "Malam"):
            return api_error("Isi nama pengguna, nama staff, kata sandi minimal 8 karakter, dan shift.")
        try:
            get_db().execute(
                """INSERT INTO users (username, password_hash, role, display_name, shift_type, active, created_at)
                   VALUES (?, ?, 'Kasir', ?, ?, 1, ?)""",
                (username, generate_password_hash(password), name, shift_type, now_iso()),
            )
        except sqlite3.IntegrityError:
            return api_error("Nama pengguna sudah digunakan.")
        log_action(get_db(), session["username"], f"Menambahkan staff {name}")
        return jsonify({"username": username}), 201

    @app.patch("/api/staff/<username>")
    @require_roles("Admin")
    def update_staff(username):
        active = read_json().get("active")
        if not isinstance(active, bool) or username == session["username"]:
            return api_error("Status staff tidak valid.")
        cursor = get_db().execute("UPDATE users SET active=? WHERE username=? AND role='Kasir'", (int(active), username))
        if not cursor.rowcount:
            return api_error("Staff tidak ditemukan.", 404)
        log_action(get_db(), session["username"], f"{'Mengaktifkan' if active else 'Menonaktifkan'} staff {username}")
        return jsonify({"active": active})

    @app.get("/api/schedules")
    @require_roles("Admin")
    def schedules():
        start = request.args.get("from", date.today().isoformat())
        end = request.args.get("to", (date.fromisoformat(start) + timedelta(days=6)).isoformat())
        rows = get_db().execute(
            """SELECT s.*, u.display_name FROM shift_schedules s
               JOIN users u ON u.username=s.username
               WHERE s.schedule_date BETWEEN ? AND ? ORDER BY s.schedule_date, u.display_name""",
            (start, end),
        ).fetchall()
        return jsonify([dict(row) for row in rows])

    @app.put("/api/schedules")
    @require_roles("Admin")
    def save_schedule():
        body = read_json()
        username = str(body.get("username", "")).strip()
        schedule_date = str(body.get("date", ""))
        shift_type = body.get("shift_type")
        if not valid_date(schedule_date) or shift_type not in ("Pagi", "Siang", "Malam", "Libur"):
            return api_error("Tanggal atau jenis shift tidak valid.")
        user = get_db().execute(
            "SELECT username FROM users WHERE username=? AND role='Kasir' AND active=1", (username,)
        ).fetchone()
        if not user:
            return api_error("Staff aktif tidak ditemukan.", 404)
        get_db().execute(
            """INSERT INTO shift_schedules (username, schedule_date, shift_type)
               VALUES (?, ?, ?) ON CONFLICT(username, schedule_date)
               DO UPDATE SET shift_type=excluded.shift_type""",
            (username, schedule_date, shift_type),
        )
        log_action(get_db(), session["username"], f"Memperbarui jadwal {username} tanggal {schedule_date}")
        return jsonify({"ok": True})

    @app.get("/api/payroll")
    @require_roles("Admin")
    def payroll():
        month = request.args.get("month", date.today().strftime("%Y-%m"))
        if len(month) != 7 or month[4] != "-" or not valid_date(f"{month}-01"):
            return api_error("Gunakan format bulan YYYY-MM.")
        rate = get_db().execute("SELECT daily_rate FROM payroll_settings WHERE id=1").fetchone()["daily_rate"]
        start = f"{month}-01"
        next_month = (date.fromisoformat(start).replace(day=28) + timedelta(days=4)).replace(day=1).isoformat()
        rows = get_db().execute(
            """SELECT u.username, u.display_name,
                      COUNT(a.id) AS paid_days,
                      COUNT(a.id) * ? AS salary
               FROM users u LEFT JOIN attendance a
                 ON a.username=u.username AND a.attendance_date>=? AND a.attendance_date<?
               WHERE u.role='Kasir' GROUP BY u.username ORDER BY u.display_name""",
            (rate, start, next_month),
        ).fetchall()
        return jsonify({"month": month, "daily_rate": rate, "staff": [dict(row) for row in rows]})

    @app.put("/api/payroll/rate")
    @require_roles("Admin")
    def set_pay_rate():
        amount = parse_amount(read_json().get("daily_rate"))
        if amount is None:
            return api_error("Tarif harian harus lebih dari nol.")
        get_db().execute("UPDATE payroll_settings SET daily_rate=? WHERE id=1", (amount,))
        log_action(get_db(), session["username"], f"Mengubah tarif harian menjadi Rp{amount}")
        return jsonify({"daily_rate": amount})

    @app.get("/api/reports")
    @require_roles()
    def reports():
        start, end = request.args.get("from", ""), request.args.get("to", "")
        rows = get_db().execute(
            """SELECT kind, category, SUM(amount) AS total, COUNT(*) AS count
               FROM transactions WHERE (?='' OR transaction_date>=?) AND (?='' OR transaction_date<=?)
               GROUP BY kind, category ORDER BY kind, category""",
            (start, start, end, end),
        ).fetchall()
        incoming = sum(row["total"] for row in rows if row["kind"] == "Masuk")
        outgoing = sum(row["total"] for row in rows if row["kind"] == "Keluar")
        return jsonify({
            "from": start, "to": end, "incoming": incoming, "outgoing": outgoing,
            "net": incoming - outgoing, "categories": [dict(row) for row in rows],
        })

    @app.get("/api/room-rates")
    @require_roles()
    def room_rates():
        return jsonify([dict(row) for row in get_db().execute("SELECT * FROM room_rates ORDER BY room_type")])

    @app.put("/api/room-rates")
    @require_roles("Admin")
    def set_room_rate():
        body = read_json()
        room_type = str(body.get("room_type", "")).strip()
        rate = parse_amount(body.get("nightly_rate"))
        if not room_type or rate is None:
            return api_error("Jenis kamar dan tarif positif wajib diisi.")
        get_db().execute(
            """INSERT INTO room_rates (room_type, nightly_rate) VALUES (?, ?)
               ON CONFLICT(room_type) DO UPDATE SET nightly_rate=excluded.nightly_rate""",
            (room_type, rate),
        )
        log_action(get_db(), session["username"], f"Mengatur tarif {room_type}: Rp{rate}")
        return jsonify({"room_type": room_type, "nightly_rate": rate})

    @app.get("/api/activity")
    @require_roles("Admin")
    def activity():
        rows = get_db().execute(
            """SELECT l.*, u.display_name FROM activity_log l
               LEFT JOIN users u ON u.username=l.username ORDER BY l.id DESC LIMIT 300"""
        ).fetchall()
        return jsonify([dict(row) for row in rows])

    @app.get("/api/backup")
    @require_roles("Admin")
    def backup():
        conn = get_db()
        tables = (
            "users", "categories", "transactions", "expenses", "reservations",
            "deposits", "shifts", "attendance", "shift_schedules", "room_rates",
            "payroll_settings", "activity_log",
        )
        data = {}
        for table in tables:
            query = ('SELECT username, role, display_name, shift_type, active, created_at FROM users'
                     if table == "users" else f'SELECT * FROM "{table}"')
            data[table] = [dict(row) for row in conn.execute(query)]
        return jsonify({"format": "puri-yaksa-backup-v1", "created_at": now_iso(), "data": data})

    return app


def get_db():
    if "db" not in g:
        conn = sqlite3.connect(current_app_config_database())
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def current_app_config_database():
    from flask import current_app
    return current_app.config["DATABASE"]


def current_user():
    username = session.get("username")
    if not username:
        return None
    return get_db().execute(
        "SELECT username, role, display_name, active FROM users WHERE username=? AND active=1",
        (username,),
    ).fetchone()


def user_payload(user):
    return {
        "username": user["username"],
        "role": user["role"],
        "display_name": user["display_name"],
        "role_label": "Manager" if user["role"] == "Admin" else "Front Office",
    }


def active_shift(conn, username):
    return conn.execute(
        "SELECT id, shift_type, started_at FROM shifts WHERE username=? AND ended_at IS NULL ORDER BY id DESC LIMIT 1",
        (username,),
    ).fetchone()


def parse_amount(value):
    if isinstance(value, bool):
        return None
    try:
        amount = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return amount if amount > 0 else None


def valid_date(value):
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def init_db():
    conn = get_db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('Admin', 'Kasir'))
        );
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        );
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_date TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN ('Masuk', 'Keluar')),
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            amount INTEGER NOT NULL CHECK (amount > 0)
        );
        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            username TEXT NOT NULL,
            action TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS shifts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL REFERENCES users(username),
            shift_type TEXT NOT NULL CHECK (shift_type IN ('Pagi', 'Siang', 'Malam')),
            started_at TEXT NOT NULL,
            ended_at TEXT,
            handover_notes TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS reservations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_no TEXT NOT NULL UNIQUE,
            guest_name TEXT NOT NULL,
            source TEXT NOT NULL,
            room TEXT NOT NULL,
            room_type TEXT NOT NULL DEFAULT 'Standard',
            checkin_date TEXT NOT NULL,
            checkout_date TEXT NOT NULL,
            nightly_rate INTEGER NOT NULL,
            total_amount INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Dipesan',
            created_by TEXT NOT NULL REFERENCES users(username),
            shift_id INTEGER REFERENCES shifts(id),
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS deposits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reservation_id INTEGER NOT NULL REFERENCES reservations(id),
            amount INTEGER NOT NULL CHECK (amount > 0),
            due_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Ditahan',
            created_by TEXT NOT NULL REFERENCES users(username),
            created_at TEXT NOT NULL,
            settled_at TEXT,
            settled_by TEXT
        );
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            expense_date TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            amount INTEGER NOT NULL CHECK (amount > 0),
            status TEXT NOT NULL,
            created_by TEXT NOT NULL REFERENCES users(username),
            shift_id INTEGER REFERENCES shifts(id),
            created_at TEXT NOT NULL,
            decision_reason TEXT NOT NULL DEFAULT '',
            reviewed_by TEXT,
            reviewed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL REFERENCES users(username),
            attendance_date TEXT NOT NULL,
            checkin_at TEXT NOT NULL,
            checkout_at TEXT,
            signature TEXT NOT NULL,
            shift_id INTEGER REFERENCES shifts(id),
            UNIQUE(username, attendance_date)
        );
        CREATE TABLE IF NOT EXISTS shift_schedules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL REFERENCES users(username),
            schedule_date TEXT NOT NULL,
            shift_type TEXT NOT NULL,
            UNIQUE(username, schedule_date)
        );
        CREATE TABLE IF NOT EXISTS room_rates (
            room_type TEXT PRIMARY KEY,
            nightly_rate INTEGER NOT NULL CHECK (nightly_rate > 0)
        );
        CREATE TABLE IF NOT EXISTS payroll_settings (
            id INTEGER PRIMARY KEY CHECK (id=1),
            daily_rate INTEGER NOT NULL CHECK (daily_rate > 0)
        );
        """
    )
    ensure_columns(conn, "users", {
        "display_name": "TEXT NOT NULL DEFAULT ''",
        "shift_type": "TEXT NOT NULL DEFAULT 'Pagi'",
        "active": "INTEGER NOT NULL DEFAULT 1",
        "created_at": "TEXT NOT NULL DEFAULT ''",
    })
    ensure_columns(conn, "transactions", {
        "source_type": "TEXT",
        "source_id": "INTEGER",
        "created_by": "TEXT",
        "shift_id": "INTEGER",
        "created_at": "TEXT NOT NULL DEFAULT ''",
    })
    ensure_columns(conn, "reservations", {"room_type": "TEXT NOT NULL DEFAULT 'Standard'"})
    ensure_columns(conn, "activity_log", {
        "username": "TEXT NOT NULL DEFAULT 'system'",
        "action": "TEXT NOT NULL DEFAULT ''",
    })
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_transactions_source ON transactions(source_type, source_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(transaction_date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_expenses_status ON expenses(status)")
    rows = conn.execute("SELECT username, role FROM users").fetchall()
    for user in rows:
        default_name = "Admin Puri Yaksa" if user["role"] == "Admin" else user["username"].title()
        conn.execute(
            """UPDATE users SET display_name=CASE WHEN display_name='' THEN ? ELSE display_name END,
                                created_at=CASE WHEN created_at='' THEN ? ELSE created_at END
               WHERE username=?""",
            (default_name, now_iso(), user["username"]),
        )
    conn.execute("INSERT OR IGNORE INTO categories (name) VALUES ('Reservasi')")
    conn.execute("INSERT OR IGNORE INTO categories (name) VALUES ('Deposit hangus')")
    conn.execute("INSERT OR IGNORE INTO room_rates (room_type, nightly_rate) VALUES ('Standard', 350000)")
    conn.execute("INSERT OR IGNORE INTO payroll_settings (id, daily_rate) VALUES (1, 100000)")
    if not rows:
        conn.execute(
            "INSERT INTO users (username, password_hash, role, display_name, shift_type, active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
            ("admin", generate_password_hash("admin123"), "Admin", "Manager Puri Yaksa", "Pagi", now_iso()),
        )
        conn.execute(
            "INSERT INTO users (username, password_hash, role, display_name, shift_type, active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
            ("kasir", generate_password_hash("kasir123"), "Kasir", "Front Office Puri Yaksa", "Pagi", now_iso()),
        )
    conn.commit()


def ensure_columns(conn, table, columns):
    existing = {row["name"] for row in conn.execute(f'PRAGMA table_info("{table}")')}
    for name, definition in columns.items():
        if name not in existing:
            conn.execute(f'ALTER TABLE "{table}" ADD COLUMN "{name}" {definition}')


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=False)
