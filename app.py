from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import sqlite3
from datetime import date
import smtplib
import uuid
import os
import math
import secrets
from html import escape
from urllib.parse import urlparse
from werkzeug.security import generate_password_hash, check_password_hash
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.environ.get("DATABASE_PATH") or os.path.join(BASE_DIR, "college.db")
APP_URL = os.environ.get("APP_URL", "http://127.0.0.1:5000")

# Email settings come from environment variables or .env. Never write them in code.
MAIL_USER = os.environ.get("MAIL_USER", "")
MAIL_PASS = os.environ.get("MAIL_PASS", "")
MAIL_FROM = f"VIT-AP University <{MAIL_USER}>"

@app.before_request
def block_cross_site_posts():
    """CSRF guard: reject POSTs that come from another website."""
    origin = request.headers.get("Origin")
    if request.method == "POST" and origin and urlparse(origin).netloc != request.host:
        return "Cross-site request blocked", 403

def money(value):
    """Return a positive finite number, or None."""
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) and n > 0 else None

def save_gpa(c, student_id, form):
    for key, val in form.items():
        if key.startswith("gpa_sem_") and val.strip():
            sem, gpa = int(key[8:]), float(val)
            if 1 <= sem <= 8 and 0 <= gpa <= 10:
                c.execute("INSERT OR REPLACE INTO student_gpa(student_id,semester,gpa) VALUES(?,?,?)",
                          (student_id, sem, gpa))

def check_login(table, id_col, user_id, password):
    conn = get_db()
    row = conn.execute(f"SELECT password FROM {table} WHERE {id_col}=?", (user_id,)).fetchone()
    conn.close()
    return bool(row) and check_password_hash(row["password"], password)

def send_email(to_addr, subject, html_body):
    """Send HTML email via Gmail SMTP. Returns True on success."""
    if not (MAIL_USER and MAIL_PASS) or not to_addr or "@" not in to_addr:
        return False
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = MAIL_FROM
        msg["To"]      = to_addr
        msg.attach(MIMEText(html_body, "html"))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=8) as server:
            server.login(MAIL_USER, MAIL_PASS)
            server.sendmail(MAIL_USER, to_addr, msg.as_string())
        return True
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")
        return False

def student_welcome_email(name, student_id, email, password):
    name, password = escape(name), escape(password)
    subject = f"Welcome to VIT-AP University – Your Login Credentials"
    html = f"""
    <div style="font-family:Arial,sans-serif;max-width:560px;margin:auto;border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;">
      <div style="background:linear-gradient(135deg,#003087,#0047b3);padding:28px 32px;text-align:center;">
        <h1 style="color:#fff;font-size:22px;margin:0;">VIT-AP University</h1>
        <p style="color:rgba(255,255,255,.7);margin:6px 0 0;font-size:13px;">Inavolu, Amaravati – 522237</p>
      </div>
      <div style="padding:32px;">
        <p style="font-size:15px;color:#1e3a8a;margin-bottom:8px;">Dear <strong>{name}</strong>,</p>
        <p style="font-size:13px;color:#475569;margin-bottom:24px;">Welcome to VIT-AP University! Your student portal account has been created. Use the credentials below to log in.</p>
        <div style="background:#f0f4ff;border:1px solid #c7d7f5;border-radius:8px;padding:20px;margin-bottom:24px;">
          <table style="width:100%;font-size:13px;color:#334155;">
            <tr><td style="padding:6px 0;color:#64748b;font-weight:600;">Student ID</td><td style="padding:6px 0;"><strong style="color:#f47920;font-size:15px;">{student_id}</strong></td></tr>
            <tr><td style="padding:6px 0;color:#64748b;font-weight:600;">Password</td><td style="padding:6px 0;"><strong style="color:#003087;">{password}</strong></td></tr>
            <tr><td style="padding:6px 0;color:#64748b;font-weight:600;">Portal</td><td style="padding:6px 0;"><a href="{APP_URL}/student_login" style="color:#0047b3;">{APP_URL}/student_login</a></td></tr>
          </table>
        </div>
        <p style="font-size:12px;color:#94a3b8;">Please change your password after first login. If you did not expect this email, contact the admin office.</p>
      </div>
      <div style="background:#f8faff;padding:16px 32px;text-align:center;border-top:1px solid #e2e8f0;">
        <p style="font-size:11px;color:#94a3b8;">© VIT-AP University · Academic Management System</p>
      </div>
    </div>"""
    return send_email(email, subject, html)

def faculty_welcome_email(name, faculty_id, email, password):
    name, password = escape(name), escape(password)
    subject = f"VIT-AP University – Faculty Portal Access"
    html = f"""
    <div style="font-family:Arial,sans-serif;max-width:560px;margin:auto;border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;">
      <div style="background:linear-gradient(135deg,#003087,#0ea5e9);padding:28px 32px;text-align:center;">
        <h1 style="color:#fff;font-size:22px;margin:0;">VIT-AP University</h1>
        <p style="color:rgba(255,255,255,.7);margin:6px 0 0;font-size:13px;">Faculty Portal Credentials</p>
      </div>
      <div style="padding:32px;">
        <p style="font-size:15px;color:#1e3a8a;margin-bottom:8px;">Dear <strong>{name}</strong>,</p>
        <p style="font-size:13px;color:#475569;margin-bottom:24px;">You have been registered as a faculty member at VIT-AP University. Your portal login details are below.</p>
        <div style="background:#f0f9ff;border:1px solid #bae6fd;border-radius:8px;padding:20px;margin-bottom:24px;">
          <table style="width:100%;font-size:13px;color:#334155;">
            <tr><td style="padding:6px 0;color:#64748b;font-weight:600;">Faculty ID</td><td style="padding:6px 0;"><strong style="color:#0ea5e9;font-size:15px;">{faculty_id}</strong></td></tr>
            <tr><td style="padding:6px 0;color:#64748b;font-weight:600;">Password</td><td style="padding:6px 0;"><strong style="color:#003087;">{password}</strong></td></tr>
          </table>
        </div>
        <p style="font-size:12px;color:#94a3b8;">Please change your password after first login.</p>
      </div>
      <div style="background:#f8faff;padding:16px 32px;text-align:center;border-top:1px solid #e2e8f0;">
        <p style="font-size:11px;color:#94a3b8;">© VIT-AP University · Academic Management System</p>
      </div>
    </div>"""
    return send_email(email, subject, html)

# ── DATABASE ──────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db(); c = conn.cursor()

    c.execute("""CREATE TABLE IF NOT EXISTS students(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT UNIQUE, name TEXT, department TEXT,
        year TEXT, email TEXT, password TEXT)""")

    c.execute("""CREATE TABLE IF NOT EXISTS faculty(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        faculty_id TEXT UNIQUE, name TEXT, department TEXT,
        cabin TEXT, subject TEXT, email TEXT, password TEXT)""")

    # Add email col to faculty if missing (migration)
    try:
        c.execute("ALTER TABLE faculty ADD COLUMN email TEXT DEFAULT ''")
    except: pass

    c.execute("""CREATE TABLE IF NOT EXISTS admin(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        admin_id TEXT UNIQUE, password TEXT)""")
    admin_id = os.environ.get("ADMIN_ID", "admin123")
    admin_pw = os.environ.get("ADMIN_PASSWORD")
    c.execute("INSERT OR IGNORE INTO admin(admin_id,password) VALUES(?,?)", (admin_id, admin_pw or "1234"))
    if admin_pw:  # an environment password replaces the demo one
        c.execute("DELETE FROM admin WHERE admin_id<>?", (admin_id,))
        c.execute("UPDATE admin SET password=? WHERE admin_id=?", (generate_password_hash(admin_pw), admin_id))

    c.execute("""CREATE TABLE IF NOT EXISTS attendance(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT, subject TEXT, status TEXT, date TEXT)""")

    c.execute("""CREATE TABLE IF NOT EXISTS marks(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT, subject TEXT,
        internal1 INTEGER, internal2 INTEGER, semester INTEGER)""")

    c.execute("""CREATE TABLE IF NOT EXISTS fees(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT UNIQUE, total_fee REAL DEFAULT 0,
        paid REAL DEFAULT 0, due_date TEXT)""")

    c.execute("""CREATE TABLE IF NOT EXISTS salary(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        faculty_id TEXT, month TEXT, amount REAL, status TEXT DEFAULT 'Pending')""")

    c.execute("""CREATE TABLE IF NOT EXISTS exam_schedule(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject TEXT, exam_type TEXT, exam_date TEXT,
        venue TEXT, department TEXT, invigilator_id TEXT)""")

    c.execute("""CREATE TABLE IF NOT EXISTS student_registrations(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT, subject TEXT, faculty_id TEXT,
        UNIQUE(student_id, subject))""")

    c.execute("""CREATE TABLE IF NOT EXISTS student_gpa(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT, semester INTEGER, gpa REAL,
        UNIQUE(student_id, semester))""")

    # FINES table
    c.execute("""CREATE TABLE IF NOT EXISTS fines(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT, reason TEXT, amount REAL,
        status TEXT DEFAULT 'Unpaid', issued_date TEXT)""")

    # FEE PAYMENTS log
    c.execute("""CREATE TABLE IF NOT EXISTS fee_payments(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT, amount REAL,
        method TEXT, txn_id TEXT, payment_date TEXT)""")

    # Seed exams
    c.execute("SELECT COUNT(*) FROM exam_schedule")
    if c.fetchone()[0] == 0:
        exams = [
            ("DBMS","Mid Term","2026-04-05","Block A-204","Computer Science","FAC101"),
            ("Machine Learning","Mid Term","2026-04-07","Block B-101","Computer Science","FAC102"),
            ("Operating Systems","Mid Term","2026-04-09","Block A-301","Computer Science","FAC103"),
            ("Computer Networks","Semester","2026-05-20","Block C-102","Computer Science","FAC104"),
            ("Software Engineering","Semester","2026-05-22","Block A-204","Computer Science","FAC105"),
            ("Data Science","Semester","2026-05-25","Block B-201","Computer Science",""),
        ]
        c.executemany("INSERT INTO exam_schedule(subject,exam_type,exam_date,venue,department,invigilator_id) VALUES(?,?,?,?,?,?)", exams)

    # Seed demo faculty
    c.execute("SELECT COUNT(*) FROM faculty")
    if c.fetchone()[0] == 0:
        demo = [
            ("FAC101","Dr. Ramesh Kumar","Computer Science","C-201","DBMS","ramesh@vitap.ac.in","1234"),
            ("FAC102","Dr. Priya Nair","Computer Science","C-202","Machine Learning","priya@vitap.ac.in","1234"),
            ("FAC103","Dr. Suresh Reddy","Computer Science","C-203","Operating Systems","suresh@vitap.ac.in","1234"),
            ("FAC104","Dr. Anitha Sharma","Computer Science","C-204","Computer Networks","anitha@vitap.ac.in","1234"),
            ("FAC105","Dr. Vikram Singh","Computer Science","C-205","Software Engineering","vikram@vitap.ac.in","1234"),
            ("FAC106","Dr. Meena Iyer","Electronics","E-101","Digital Circuits","meena@vitap.ac.in","1234"),
        ]
        c.executemany("INSERT OR IGNORE INTO faculty(faculty_id,name,department,cabin,subject,email,password) VALUES(?,?,?,?,?,?,?)", demo)
        for fac in demo:
            for month in ["Jan 2026","Feb 2026","Mar 2026"]:
                c.execute("INSERT INTO salary(faculty_id,month,amount,status) VALUES(?,?,75000,'Credited')",(fac[0],month))

    # Hash any plain-text passwords (new seeds and older databases)
    for table in ("admin", "students", "faculty"):
        for row in c.execute(f"SELECT id,password FROM {table}").fetchall():
            if not str(row["password"]).startswith(("scrypt:", "pbkdf2:")):
                c.execute(f"UPDATE {table} SET password=? WHERE id=?",
                          (generate_password_hash(str(row["password"])), row["id"]))

    conn.commit(); conn.close()

init_db()

# ═══════════════ HOME ═══════════════
@app.route("/")
def home():
    return render_template("Mainpage.html")

# ═══════════════ ADMIN LOGIN ═══════════════
@app.route("/admin_login", methods=["GET","POST"])
def admin_login():
    if request.method == "POST":
        user_id = request.form["adminId"].strip()
        if check_login("admin", "admin_id", user_id, request.form["password"]):
            session.clear()
            session["admin"] = user_id
            return redirect(url_for("admin_dashboard"))
        flash("Invalid Admin ID or Password","error")
    return render_template("adminlogin.html")

# ═══════════════ ADMIN DASHBOARD ═══════════════
@app.route("/admin_dashboard")
def admin_dashboard():
    if "admin" not in session: return redirect(url_for("admin_login"))
    conn=get_db(); c=conn.cursor()
    c.execute("SELECT COUNT(*) as cnt FROM students"); total_students=c.fetchone()["cnt"]
    c.execute("SELECT COUNT(*) as cnt FROM faculty");  total_faculty=c.fetchone()["cnt"]
    c.execute("SELECT COALESCE(SUM(paid),0) as cnt FROM fees"); fee_collected=c.fetchone()["cnt"]
    c.execute("SELECT * FROM students ORDER BY id DESC"); students=c.fetchall()
    c.execute("SELECT * FROM faculty ORDER BY id DESC"); faculty_list=c.fetchall()
    c.execute("SELECT * FROM student_gpa ORDER BY student_id,semester"); all_gpa=c.fetchall()
    c.execute("""SELECT es.*, f.name as invig_name FROM exam_schedule es
        LEFT JOIN faculty f ON es.invigilator_id=f.faculty_id ORDER BY es.exam_date"""); exams=c.fetchall()
    c.execute("""SELECT fi.*, s.name as student_name FROM fines fi
        LEFT JOIN students s ON fi.student_id=s.student_id ORDER BY fi.id DESC"""); fines=c.fetchall()
    c.execute("""SELECT fp.*, s.name as student_name FROM fee_payments fp
        LEFT JOIN students s ON fp.student_id=s.student_id ORDER BY fp.id DESC LIMIT 50"""); payments=c.fetchall()
    conn.close()
    return render_template("adminDashboard.html",
        total_students=total_students, total_faculty=total_faculty,
        fee_collected=fee_collected, students=students, faculty_list=faculty_list,
        all_gpa=all_gpa, exams=exams, fines=fines, payments=payments)

# ═══════════════ ADD STUDENT ═══════════════
@app.route("/add_student", methods=["POST"])
def add_student():
    if "admin" not in session: return redirect(url_for("admin_login"))
    name=request.form["name"]; department=request.form["department"]
    year=request.form.get("year","1"); email=request.form.get("email","")
    name = name.strip()
    if not name:
        flash("Name is required.","error")
        return redirect(url_for("admin_dashboard"))
    password = f"{name.split()[0].lower()}@123"   # e.g. "rahul@123"
    conn=get_db(); c=conn.cursor()
    c.execute("SELECT MAX(id) as m FROM students")
    next_num=(c.fetchone()["m"] or 0)+1
    student_id=f"STU{1000+next_num}"
    try:
        c.execute("INSERT INTO students(student_id,name,department,year,email,password) VALUES(?,?,?,?,?,?)",
                  (student_id,name,department,year,email,generate_password_hash(password)))
        c.execute("INSERT OR IGNORE INTO fees(student_id,total_fee,paid,due_date) VALUES(?,75000,0,'2026-06-30')",(student_id,))
        save_gpa(c, student_id, request.form)
        conn.commit()
        # Send welcome email
        sent = student_welcome_email(name, student_id, email, password) if email else False
        mail_note = " · Welcome email sent!" if sent else (" · (No email / mail not configured)" if email else " · No email provided")
        flash(f"Student added! ID: {student_id} | Password: {password}{mail_note}","success")
    except Exception as e:
        flash(f"Error: {str(e)}","error")
    finally:
        conn.close()
    return redirect(url_for("admin_dashboard"))

# ═══════════════ DELETE STUDENT ═══════════════
@app.route("/delete_student", methods=["POST"])
def delete_student():
    if "admin" not in session: return redirect(url_for("admin_login"))
    sid=request.form["student_id"]; conn=get_db(); c=conn.cursor()
    for tbl in ["students","fees","marks","attendance","student_registrations","student_gpa","fines","fee_payments"]:
        c.execute(f"DELETE FROM {tbl} WHERE student_id=?",(sid,))
    conn.commit(); conn.close()
    flash(f"Student {sid} and all their data deleted","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ UPDATE GPA ═══════════════
@app.route("/update_gpa", methods=["POST"])
def update_gpa():
    if "admin" not in session: return redirect(url_for("admin_login"))
    student_id=request.form["student_id"]; conn=get_db(); c=conn.cursor()
    try:
        save_gpa(c, student_id, request.form)
    except ValueError:
        flash("GPA must be a number from 0 to 10.","error")
        conn.close()
        return redirect(url_for("admin_dashboard"))
    conn.commit(); conn.close()
    flash("GPA updated successfully","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ ADD FACULTY (AJAX — stays on page) ═══════════════
@app.route("/add_faculty", methods=["POST"])
def add_faculty():
    if "admin" not in session:
        return jsonify({"ok":False,"msg":"Not authenticated"}), 401
    name=request.form["name"]; department=request.form["department"]
    cabin=request.form["cabin"]; subject=request.form.get("subject","")
    email=request.form.get("email","")
    name = name.strip()
    if not name:
        return jsonify({"ok":False,"msg":"Name is required."})
    password = f"{name.split()[0].lower()}@123"
    conn=get_db(); c=conn.cursor()
    c.execute("SELECT MAX(id) as m FROM faculty")
    next_num=(c.fetchone()["m"] or 0)+1
    faculty_id=f"FAC{100+next_num}"
    try:
        c.execute("INSERT INTO faculty(faculty_id,name,department,cabin,subject,email,password) VALUES(?,?,?,?,?,?,?)",
                  (faculty_id,name,department,cabin,subject,email,generate_password_hash(password)))
        for month in ["Jan 2026","Feb 2026","Mar 2026"]:
            c.execute("INSERT INTO salary(faculty_id,month,amount,status) VALUES(?,?,75000,'Credited')",(faculty_id,month))
        conn.commit()
        sent = faculty_welcome_email(name, faculty_id, email, password) if email else False
        mail_note = "Welcome email sent!" if sent else ("No email/mail not configured" if email else "No email provided")
        return jsonify({
            "ok": True,
            "msg": f"Faculty added! ID: {faculty_id} | Password: {password} | {mail_note}",
            "faculty": {
                "faculty_id": faculty_id, "name": name, "department": department,
                "cabin": cabin, "subject": subject or "—", "email": email or "—"
            }
        })
    except Exception as e:
        return jsonify({"ok":False,"msg":str(e)})
    finally:
        conn.close()

# ═══════════════ DELETE FACULTY ═══════════════
@app.route("/delete_faculty", methods=["POST"])
def delete_faculty():
    if "admin" not in session: return redirect(url_for("admin_login"))
    fid=request.form["faculty_id"]; conn=get_db(); c=conn.cursor()
    c.execute("DELETE FROM faculty WHERE faculty_id=?",(fid,))
    c.execute("DELETE FROM salary WHERE faculty_id=?",(fid,))
    c.execute("DELETE FROM student_registrations WHERE faculty_id=?",(fid,))
    c.execute("UPDATE exam_schedule SET invigilator_id='' WHERE invigilator_id=?",(fid,))
    conn.commit(); conn.close()
    flash(f"Faculty {fid} deleted","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ UPDATE FEE (Admin - adds to existing paid amount) ═══════════════
@app.route("/update_fee", methods=["POST"])
def update_fee():
    if "admin" not in session: return redirect(url_for("admin_login"))
    conn=get_db(); c=conn.cursor()
    student_id = request.form["student_id"]
    try:
        paid = float(request.form["paid"])
        if not math.isfinite(paid) or paid < 0:
            raise ValueError
    except ValueError:
        flash("Invalid amount entered.","error")
        return redirect(url_for("admin_dashboard"))
    # Fetch current fee record to validate
    c.execute("SELECT total_fee, paid FROM fees WHERE student_id=?",(student_id,))
    row = c.fetchone()
    if row:
        new_paid = min(paid, row["total_fee"])  # cap at total fee
        c.execute("UPDATE fees SET paid=? WHERE student_id=?",(new_paid, student_id))
    conn.commit(); conn.close()
    flash("Fee updated","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ EDIT STUDENT ═══════════════
@app.route("/edit_student", methods=["POST"])
def edit_student():
    if "admin" not in session: return redirect(url_for("admin_login"))
    sid = request.form["student_id"]
    name = request.form["name"]
    department = request.form["department"]
    year = request.form.get("year","1")
    email = request.form.get("email","")
    conn=get_db(); c=conn.cursor()
    c.execute("UPDATE students SET name=?,department=?,year=?,email=? WHERE student_id=?",
              (name,department,year,email,sid))
    conn.commit(); conn.close()
    flash(f"Student {sid} updated successfully","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ EDIT FACULTY ═══════════════
@app.route("/edit_faculty", methods=["POST"])
def edit_faculty():
    if "admin" not in session: return redirect(url_for("admin_login"))
    fid = request.form["faculty_id"]
    name = request.form["name"]
    department = request.form["department"]
    cabin = request.form["cabin"]
    subject = request.form.get("subject","")
    email = request.form.get("email","")
    conn=get_db(); c=conn.cursor()
    c.execute("UPDATE faculty SET name=?,department=?,cabin=?,subject=?,email=? WHERE faculty_id=?",
              (name,department,cabin,subject,email,fid))
    conn.commit(); conn.close()
    flash(f"Faculty {fid} updated successfully","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ CHANGE PASSWORD (Student) ═══════════════
@app.route("/change_password_student", methods=["POST"])
def change_password_student():
    if "student_id" not in session: return redirect(url_for("student_login"))
    sid = session["student_id"]
    old_pw = request.form["old_password"]
    new_pw = request.form["new_password"]
    confirm_pw = request.form["confirm_password"]
    if new_pw != confirm_pw:
        flash("New passwords do not match.","error")
        return redirect(url_for("student_dashboard"))
    if len(new_pw) < 6:
        flash("Password must be at least 6 characters.","error")
        return redirect(url_for("student_dashboard"))
    conn=get_db(); c=conn.cursor()
    c.execute("SELECT password FROM students WHERE student_id=?",(sid,))
    row = c.fetchone()
    if not row or not check_password_hash(row["password"], old_pw):
        conn.close()
        flash("Current password is incorrect.","error")
        return redirect(url_for("student_dashboard"))
    c.execute("UPDATE students SET password=? WHERE student_id=?",(generate_password_hash(new_pw),sid))
    conn.commit(); conn.close()
    flash("Password changed successfully!","success")
    return redirect(url_for("student_dashboard"))

# ═══════════════ CHANGE PASSWORD (Faculty) ═══════════════
@app.route("/change_password_faculty", methods=["POST"])
def change_password_faculty():
    if "faculty_id" not in session: return redirect(url_for("faculty_login"))
    fid = session["faculty_id"]
    old_pw = request.form["old_password"]
    new_pw = request.form["new_password"]
    confirm_pw = request.form["confirm_password"]
    if new_pw != confirm_pw:
        flash("New passwords do not match.","error")
        return redirect(url_for("faculty_dashboard"))
    if len(new_pw) < 6:
        flash("Password must be at least 6 characters.","error")
        return redirect(url_for("faculty_dashboard"))
    conn=get_db(); c=conn.cursor()
    c.execute("SELECT password FROM faculty WHERE faculty_id=?",(fid,))
    row = c.fetchone()
    if not row or not check_password_hash(row["password"], old_pw):
        conn.close()
        flash("Current password is incorrect.","error")
        return redirect(url_for("faculty_dashboard"))
    c.execute("UPDATE faculty SET password=? WHERE faculty_id=?",(generate_password_hash(new_pw),fid))
    conn.commit(); conn.close()
    flash("Password changed successfully!","success")
    return redirect(url_for("faculty_dashboard"))

# ═══════════════ APPROVE SALARY ═══════════════
@app.route("/approve_salary", methods=["POST"])
def approve_salary():
    if "admin" not in session: return redirect(url_for("admin_login"))
    if money(request.form.get("amount")) is None:
        flash("Enter a valid amount.","error")
        return redirect(url_for("admin_dashboard"))
    conn=get_db(); c=conn.cursor()
    c.execute("INSERT INTO salary(faculty_id,month,amount,status) VALUES(?,?,?,'Credited')",
              (request.form["faculty_id"],request.form["month"],request.form["amount"]))
    conn.commit(); conn.close()
    flash("Salary approved","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ ASSIGN SUBJECT ═══════════════
@app.route("/assign_subject", methods=["POST"])
def assign_subject():
    if "admin" not in session: return redirect(url_for("admin_login"))
    conn=get_db(); c=conn.cursor()
    c.execute("UPDATE faculty SET subject=? WHERE faculty_id=?",(request.form["subject"],request.form["faculty_id"]))
    conn.commit(); conn.close()
    flash("Subject assigned","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ ADD EXAM ═══════════════
@app.route("/add_exam", methods=["POST"])
def add_exam():
    if "admin" not in session: return redirect(url_for("admin_login"))
    conn=get_db(); c=conn.cursor()
    c.execute("INSERT INTO exam_schedule(subject,exam_type,exam_date,venue,department,invigilator_id) VALUES(?,?,?,?,?,?)",
              (request.form["subject"],request.form["exam_type"],request.form["exam_date"],
               request.form["venue"],request.form["department"],request.form.get("invigilator_id","")))
    conn.commit(); conn.close()
    flash(f"Exam for '{request.form['subject']}' announced","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ DELETE EXAM ═══════════════
@app.route("/delete_exam", methods=["POST"])
def delete_exam():
    if "admin" not in session: return redirect(url_for("admin_login"))
    conn=get_db(); c=conn.cursor()
    c.execute("DELETE FROM exam_schedule WHERE id=?",(request.form["exam_id"],))
    conn.commit(); conn.close()
    flash("Exam deleted","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ ASSIGN INVIGILATION ═══════════════
@app.route("/assign_invigilation", methods=["POST"])
def assign_invigilation():
    if "admin" not in session: return redirect(url_for("admin_login"))
    conn=get_db(); c=conn.cursor()
    c.execute("UPDATE exam_schedule SET invigilator_id=? WHERE id=?",(request.form["faculty_id"],request.form["exam_id"]))
    conn.commit(); conn.close()
    flash("Invigilator assigned","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ ADD FINE ═══════════════
@app.route("/add_fine", methods=["POST"])
def add_fine():
    if "admin" not in session: return redirect(url_for("admin_login"))
    if money(request.form.get("amount")) is None:
        flash("Enter a valid amount.","error")
        return redirect(url_for("admin_dashboard"))
    conn=get_db(); c=conn.cursor()
    c.execute("INSERT INTO fines(student_id,reason,amount,status,issued_date) VALUES(?,?,?,'Unpaid',?)",
              (request.form["student_id"],request.form["reason"],
               request.form["amount"],str(date.today())))
    conn.commit(); conn.close()
    flash(f"Fine issued to {request.form['student_id']}","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ CLEAR FINE ═══════════════
@app.route("/clear_fine", methods=["POST"])
def clear_fine():
    if "admin" not in session: return redirect(url_for("admin_login"))
    conn=get_db(); c=conn.cursor()
    c.execute("UPDATE fines SET status='Paid' WHERE id=?",(request.form["fine_id"],))
    conn.commit(); conn.close()
    flash("Fine marked as paid","success")
    return redirect(url_for("admin_dashboard"))

# ═══════════════ STUDENT LOGIN ═══════════════
@app.route("/student_login", methods=["GET","POST"])
def student_login():
    if request.method == "POST":
        user_id = request.form["studentId"].strip()
        if check_login("students", "student_id", user_id, request.form["password"]):
            session.clear()
            session["student_id"] = user_id
            return redirect(url_for("student_dashboard"))
        flash("Invalid Student ID or Password","error")
    return render_template("StudentLogin.html")

# ═══════════════ STUDENT DASHBOARD ═══════════════
@app.route("/student_dashboard")
def student_dashboard():
    if "student_id" not in session: return redirect(url_for("student_login"))
    sid=session["student_id"]; conn=get_db(); c=conn.cursor()
    c.execute("SELECT * FROM students WHERE student_id=?",(sid,)); student=c.fetchone()
    c.execute("SELECT * FROM marks WHERE student_id=?",(sid,)); marks=c.fetchall()
    c.execute("SELECT * FROM fees WHERE student_id=?",(sid,)); fee=c.fetchone()
    c.execute("""SELECT sr.subject, sr.faculty_id, f.name as faculty_name
        FROM student_registrations sr LEFT JOIN faculty f ON sr.faculty_id=f.faculty_id
        WHERE sr.student_id=?""",(sid,)); registrations=c.fetchall()
    registered_subjects=[r["subject"] for r in registrations]
    if registered_subjects:
        ph=",".join("?"*len(registered_subjects))
        c.execute(f"""SELECT es.*, f.name as invig_name FROM exam_schedule es
            LEFT JOIN faculty f ON es.invigilator_id=f.faculty_id
            WHERE es.subject IN ({ph}) ORDER BY es.exam_date""", registered_subjects)
        exams=c.fetchall()
    else:
        c.execute("""SELECT es.*, f.name as invig_name FROM exam_schedule es
            LEFT JOIN faculty f ON es.invigilator_id=f.faculty_id
            WHERE es.department=? ORDER BY es.exam_date""",(student["department"],))
        exams=c.fetchall()
    c.execute("""SELECT subject, COUNT(*) as total,
        SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) as present
        FROM attendance WHERE student_id=? GROUP BY subject""",(sid,)); attendance=c.fetchall()
    c.execute("SELECT * FROM faculty ORDER BY name"); faculty_list=c.fetchall()
    c.execute("SELECT * FROM student_gpa WHERE student_id=? ORDER BY semester",(sid,)); gpa_records=c.fetchall()
    c.execute("SELECT * FROM fines WHERE student_id=? ORDER BY id DESC",(sid,)); fines=c.fetchall()
    c.execute("SELECT * FROM fee_payments WHERE student_id=? ORDER BY id DESC",(sid,)); fee_payments=c.fetchall()
    conn.close()
    return render_template("studentDashboard.html",
        student=student, marks=marks, fee=fee, exams=exams,
        attendance=attendance, faculty_list=faculty_list,
        registrations=registrations, registered_subjects=registered_subjects,
        gpa_records=gpa_records, fines=fines, fee_payments=fee_payments)

# ═══════════════ PAY FEE (Student) ═══════════════
@app.route("/pay_fee", methods=["POST"])
def pay_fee():
    if "student_id" not in session: return redirect(url_for("student_login"))
    sid=session["student_id"]
    try:
        amount=float(request.form["amount"])
    except (ValueError, KeyError):
        flash("Invalid amount entered.","error")
        return redirect(url_for("student_dashboard"))
    if not math.isfinite(amount) or amount <= 0:
        flash("Amount must be greater than zero.","error")
        return redirect(url_for("student_dashboard"))
    method=request.form.get("method","Online")
    txn_id="TXN"+str(uuid.uuid4().hex[:8]).upper()
    conn=get_db(); c=conn.cursor()
    # Check balance before paying
    c.execute("SELECT total_fee, paid FROM fees WHERE student_id=?",(sid,))
    fee_row = c.fetchone()
    if fee_row:
        balance = fee_row["total_fee"] - fee_row["paid"]
        if amount > balance:
            conn.close()
            flash(f"Amount ₹{amount:,.0f} exceeds your balance of ₹{balance:,.0f}.","error")
            return redirect(url_for("student_dashboard"))
    # Update fees.paid
    c.execute("UPDATE fees SET paid=paid+? WHERE student_id=?",(amount,sid))
    # Log payment
    c.execute("INSERT INTO fee_payments(student_id,amount,method,txn_id,payment_date) VALUES(?,?,?,?,?)",
              (sid,amount,method,txn_id,str(date.today())))
    conn.commit(); conn.close()
    flash(f"Payment of ₹{amount:,.0f} successful! Transaction ID: {txn_id}","success")
    return redirect(url_for("student_dashboard"))

# ═══════════════ REGISTER SUBJECT ═══════════════
@app.route("/register_subject", methods=["POST"])
def register_subject():
    if "student_id" not in session: return redirect(url_for("student_login"))
    sid=session["student_id"]; subject=request.form["subject"]; faculty_id=request.form["faculty_id"]
    conn=get_db(); c=conn.cursor()
    try:
        c.execute("INSERT OR REPLACE INTO student_registrations(student_id,subject,faculty_id) VALUES(?,?,?)",(sid,subject,faculty_id))
        conn.commit(); flash(f"Registered for '{subject}'!","success")
    except Exception as e: flash(f"Error: {str(e)}","error")
    finally: conn.close()
    return redirect(url_for("student_dashboard"))

# ═══════════════ DROP SUBJECT ═══════════════
@app.route("/drop_subject", methods=["POST"])
def drop_subject():
    if "student_id" not in session: return redirect(url_for("student_login"))
    sid=session["student_id"]; subject=request.form["subject"]
    conn=get_db(); c=conn.cursor()
    c.execute("DELETE FROM student_registrations WHERE student_id=? AND subject=?",(sid,subject))
    conn.commit(); conn.close()
    flash(f"Dropped '{subject}'","success")
    return redirect(url_for("student_dashboard"))

# ═══════════════ FACULTY LOGIN ═══════════════
@app.route("/faculty_login", methods=["GET","POST"])
def faculty_login():
    if request.method == "POST":
        user_id = request.form["facultyId"].strip()
        if check_login("faculty", "faculty_id", user_id, request.form["password"]):
            session.clear()
            session["faculty_id"] = user_id
            return redirect(url_for("faculty_dashboard"))
        flash("Invalid Faculty ID or Password","error")
    return render_template("facultylogin.html")

# ═══════════════ FACULTY DASHBOARD ═══════════════
@app.route("/faculty_dashboard")
def faculty_dashboard():
    if "faculty_id" not in session: return redirect(url_for("faculty_login"))
    fid=session["faculty_id"]; conn=get_db(); c=conn.cursor()
    c.execute("SELECT * FROM faculty WHERE faculty_id=?",(fid,)); faculty=c.fetchone()
    c.execute("""SELECT s.* FROM students s
        INNER JOIN student_registrations sr ON s.student_id=sr.student_id
        WHERE sr.faculty_id=? ORDER BY s.name""",(fid,)); students=c.fetchall()
    c.execute("SELECT * FROM salary WHERE faculty_id=? ORDER BY id DESC",(fid,)); salary_records=c.fetchall()
    c.execute("""SELECT es.*, f.name as invig_name FROM exam_schedule es
        LEFT JOIN faculty f ON es.invigilator_id=f.faculty_id
        WHERE es.invigilator_id=? ORDER BY es.exam_date""",(fid,)); invigilation=c.fetchall()
    c.execute("""SELECT es.*, f.name as invig_name FROM exam_schedule es
        LEFT JOIN faculty f ON es.invigilator_id=f.faculty_id
        WHERE es.department=? ORDER BY es.exam_date""",(faculty["department"],)); exams=c.fetchall()
    # Fetch existing marks for this faculty subject so the form pre-fills
    existing_marks = {}
    if faculty["subject"]:
        c.execute("SELECT * FROM marks WHERE subject=?", (faculty["subject"],))
        for row in c.fetchall():
            existing_marks[row["student_id"]] = row
    conn.close()
    return render_template("facultyDashboard.html",
        faculty=faculty, students=students, salary_records=salary_records,
        exams=exams, invigilation=invigilation, existing_marks=existing_marks)

# ═══════════════ SUBMIT ATTENDANCE ═══════════════
@app.route("/submit_attendance", methods=["POST"])
def submit_attendance():
    if "faculty_id" not in session: return redirect(url_for("faculty_login"))
    subject=request.form.get("subject","General"); today=str(date.today())
    conn=get_db(); c=conn.cursor()
    own = {r["student_id"] for r in c.execute(
        "SELECT student_id FROM student_registrations WHERE faculty_id=?", (session["faculty_id"],))}
    for key,val in request.form.items():
        if key.startswith("status_"):
            sid = key[7:]
            if sid not in own or val not in ("Present","Absent"):
                continue
            c.execute("DELETE FROM attendance WHERE student_id=? AND subject=? AND date=?",(sid,subject,today))
            c.execute("INSERT INTO attendance(student_id,subject,status,date) VALUES(?,?,?,?)",
                      (sid,subject,val,today))
    conn.commit(); conn.close()
    flash("Attendance submitted!","success")
    return redirect(url_for("faculty_dashboard"))

# ═══════════════ SUBMIT MARKS ═══════════════
@app.route("/submit_marks", methods=["POST"])
def submit_marks():
    if "faculty_id" not in session: return redirect(url_for("faculty_login"))
    subject = request.form.get("subject", "").strip()
    if not subject:
        flash("Please enter a subject name.", "error")
        return redirect(url_for("faculty_dashboard"))
    conn = get_db(); c = conn.cursor()
    saved = 0
    own = {r["student_id"] for r in c.execute(
        "SELECT student_id FROM student_registrations WHERE faculty_id=?", (session["faculty_id"],))}
    for key in request.form:
        if not key.startswith("internal1_"):
            continue
        sid = key.replace("internal1_", "")
        if sid not in own:
            continue
        i1_raw  = request.form.get(f"internal1_{sid}", "").strip()
        i2_raw  = request.form.get(f"internal2_{sid}", "").strip()
        sem_raw = request.form.get(f"semester_{sid}", "").strip()
        if not i1_raw and not i2_raw and not sem_raw:
            continue
        i1  = int(i1_raw)  if i1_raw.isdigit()  else 0
        i2  = int(i2_raw)  if i2_raw.isdigit()  else 0
        sem = int(sem_raw) if sem_raw.isdigit() else 0
        c.execute("SELECT id FROM marks WHERE student_id=? AND subject=?", (sid, subject))
        if c.fetchone():
            c.execute("UPDATE marks SET internal1=?,internal2=?,semester=? WHERE student_id=? AND subject=?",
                      (i1, i2, sem, sid, subject))
        else:
            c.execute("INSERT INTO marks(student_id,subject,internal1,internal2,semester) VALUES(?,?,?,?,?)",
                      (sid, subject, i1, i2, sem))
        saved += 1
    conn.commit(); conn.close()
    if saved:
        flash(f"Marks saved for {saved} student(s) in '{subject}'!", "success")
    else:
        flash("No marks entered — fill at least one row before submitting.", "error")
    return redirect(url_for("faculty_dashboard"))

# ═══════════════ LOGOUT ═══════════════
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
