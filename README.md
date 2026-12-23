# College Management System

A Flask and SQLite web app with separate admin, faculty and student portals. This is a student project, not an official university system.

## Features
- **Admin:** manage students and faculty, GPA, fees, fines, salaries, exams and invigilation
- **Faculty:** attendance, marks, invigilation duties, salary records
- **Student:** attendance, marks, results, subject registration, exams, fee portal (demo)
- Welcome email with login details (optional, through Gmail SMTP)
- Hashed passwords and a cross-site request check

## Run it
```bash
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
cp .env.example .env           # Windows: copy .env.example .env
python app.py
```
Open http://127.0.0.1:5000. Do not open the HTML files directly: Flask has to render them.

Without `.env`, the demo admin login is `admin123` / `1234`, and seeded faculty `FAC101`–`FAC106` use `1234`. New users get `firstname@123`.

## Limitations
- **Payments are simulated.** No money moves. A real gateway (such as Razorpay test mode) would be needed.
- Default passwords are easy to guess and users are not forced to change them. Demo faculty accounts should be deleted before any public use.
- There is no login rate limiting or password reset.
- SQLite suits a demo. Hosts with temporary disks will lose the data on redeploy.
