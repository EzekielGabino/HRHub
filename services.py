# services.py - email and payroll math
import calendar, os, smtplib
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from db import mongo


def send_email(to, subject, body):
    """Sends through Gmail. Without SMTP settings, prints to the terminal."""
    user, password = os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD")
    if os.getenv("TEST_INBOX"):            # the .ph demo addresses are not real inboxes
        body, to = f"(For: {to})\n\n{body}", os.getenv("TEST_INBOX")
    if not (user and password):
        print(f"\n--- EMAIL to {to}: {subject} ---\n{body}\n")
        return False
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = user, to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as s:
            s.login(user, password)
            s.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError) as error:
        print("Email failed:", error)
        return False


def tax(t):
    """Semi-monthly withholding tax (TRAIN, 2023 onward)."""
    for over, base, rate in ((333333, 91770.70, .35), (83333, 16770.70, .30), (33333, 4270.70, .25),
                             (16667, 937.50, .20), (10417, 0, .15)):
        if t > over:
            return base + (t - over) * rate
    return 0


def night_minutes(r):
    """Minutes worked between 10 PM and 6 AM."""
    if not r.get("time_out"):
        return 0
    a, b = (int(r[k][:2]) * 60 + int(r[k][3:]) for k in ("time_in", "time_out"))
    b += 1440 if b < a else 0
    return sum(max(0, min(b, e) - max(a, s)) for s, e in ((0, 360), (1320, 1800)))


def compute(emp, email, year, month, half):
    start = date(year, month, 1 if half == 1 else 16)
    end = date(year, month, 15 if half == 1 else calendar.monthrange(year, month)[1])
    logs = list(mongo.db.attendance.find({"email": email, "date": {"$gte": str(start), "$lte": str(end)}}))
    rate, monthly_pay = emp.get("daily_rate", 0), emp.get("pay_type") == "Monthly"
    # For monthly staff the "daily_rate" box holds the MONTHLY salary
    daily = rate * 12 / 313 if monthly_pay else rate
    minute = daily / 8 / 60
    if monthly_pay:                        # absences: Monday to Saturday without a time-in
        days = [start + timedelta(i) for i in range((min(end, datetime.now(timezone(timedelta(hours=8))).date()) - start).days + 1)]
        absent = max(0, sum(d.weekday() < 6 for d in days) - len(logs))
        basic = max(0, rate / 2 - absent * daily) if logs else 0
    else:
        basic = daily * len(logs)
    month_pay = rate if monthly_pay else rate * 26
    ot = sum(r.get("overtime", 0) for r in logs) * minute * 1.25
    late = sum(r.get("late", 0) + r.get("undertime", 0) for r in logs) * minute
    allowance = emp.get("allowance", 0) / 2 if logs else 0
    # monthly contributions, split over the two cutoffs
    sss = min(max(month_pay, 5000), 35000) * .05 / 2 if logs else 0
    philhealth = min(max(month_pay, 10000), 100000) * .025 / 2 if logs else 0
    pagibig = min(month_pay, 10000) * .02 / 2 if logs else 0
    night = sum(map(night_minutes, logs)) * minute * .10
    gross = max(0, basic + ot + night - late)
    wtax = tax(max(0, gross - sss - philhealth - pagibig))
    net = max(0, gross + allowance - sss - philhealth - pagibig - wtax)
    values = dict(basic=basic, overtime=ot, night=night, late_undertime=late, allowance=allowance, sss=sss,
                  philhealth=philhealth, pagibig=pagibig, tax=wtax, net=net)
    return {"days": len(logs), **{k: round(v, 2) for k, v in values.items()}}
