import calendar
import os
from datetime import date

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for

from ai_parser import parse_user_input
from database import (
    add_task,
    create_user,
    delete_task,
    get_user_tasks,
    init_db,
    update_task_status,
    verify_user,
)
from scheduler import generate_schedule

load_dotenv()
init_db()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-in-prod")


def build_calendars(start_year: int, start_month: int, num_months: int, scheduled_dates: set[str]):
    """Builds structured month grids for Jinja2."""
    today = date.today()
    cal = calendar.Calendar(firstweekday=0)
    months_data = []

    for offset in range(num_months):
        total_months = (start_year * 12 + (start_month - 1)) + offset
        year = total_months // 12
        month = (total_months % 12) + 1
        weeks = []

        for week in cal.monthdayscalendar(year, month):
            row = []
            for day in week:
                if day == 0:
                    row.append({"day": "", "cls": ""})
                else:
                    curr = date(year, month, day)
                    if curr == today:
                        cls = "cal-today"
                    elif curr.isoformat() in scheduled_dates:
                        cls = "cal-busy"
                    else:
                        cls = ""
                    row.append({"day": day, "cls": cls})
            weeks.append(row)

        months_data.append({
            "title": date(year, month, 1).strftime("%B %Y"),
            "weeks": weeks,
        })
    return months_data


@app.route("/")
def index():
    if "user_id" not in session:
        return redirect(url_for("auth"))

    user_id = session["user_id"]
    today = date.today()

    # Persist user UI preferences in session
    weekday_hours = session.get("weekday_hours", 2.5)
    weekend_hours = session.get("weekend_hours", 5.0)
    cal_year = session.get("cal_year", today.year)
    cal_month = session.get("cal_month", today.month)
    num_months = session.get("num_months", 2)

    active_tab = request.args.get("tab", "schedule")
    view_mode = request.args.get("view", "combined")

    all_tasks = get_user_tasks(user_id)
    pending_all = [t for t in all_tasks if t["status"] == "pending"]
    completed_count = sum(1 for t in all_tasks if t["status"] == "completed")

    # Master schedule for calendar highlights
    master_result = generate_schedule(
        pending_all, mode="combined", weekday_hours=weekday_hours, weekend_hours=weekend_hours
    )
    scheduled_dates = {b["scheduled_date"] for b in master_result["schedule"]}

    # Filtered schedule for the main table
    filtered_pending = (
        pending_all if view_mode == "combined" else [t for t in pending_all if t["mode"] == view_mode]
    )
    schedule_result = generate_schedule(
        filtered_pending, mode=view_mode, weekday_hours=weekday_hours, weekend_hours=weekend_hours
    )

    calendars = build_calendars(cal_year, cal_month, num_months, scheduled_dates)
    total_hours = sum(t["estimated_hours"] for t in pending_all)
    next_deadline = pending_all[0]["deadline"] if pending_all else "None"

    return render_template(
        "dashboard.html",
        user_email=session["user_email"],
        weekday_hours=weekday_hours,
        weekend_hours=weekend_hours,
        num_months=num_months,
        calendars=calendars,
        active_tab=active_tab,
        view_mode=view_mode,
        pending_count=len(pending_all),
        total_hours=round(total_hours, 1),
        next_deadline=next_deadline,
        schedule=schedule_result["schedule"],
        warnings=schedule_result["warnings"],
        all_tasks=all_tasks,
        completed_count=completed_count,
    )


@app.route("/auth", methods=["GET"])
def auth():
    if "user_id" in session:
        return redirect(url_for("index"))
    return render_template("auth.html")


@app.route("/login", methods=["POST"])
def login():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    uid = verify_user(email, password)
    if uid:
        session["user_id"] = uid
        session["user_email"] = email
        return redirect(url_for("index"))
    flash("Invalid email or password.", "error")
    return redirect(url_for("auth"))


@app.route("/signup", methods=["POST"])
def signup():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")

    if "@" not in email or "." not in email:
        flash("Please enter a valid email address.", "error")
    elif len(password) < 6:
        flash("Password must be at least 6 characters.", "error")
    elif password != confirm:
        flash("Passwords do not match.", "error")
    elif create_user(email, password):
        flash("Account created! You can now sign in.", "success")
    else:
        flash("An account with this email already exists.", "error")
    return redirect(url_for("auth"))


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth"))


@app.route("/update-settings", methods=["POST"])
def update_settings():
    if "user_id" not in session:
        return redirect(url_for("auth"))
    session["weekday_hours"] = float(request.form.get("weekday_hours", 2.5))
    session["weekend_hours"] = float(request.form.get("weekend_hours", 5.0))
    return redirect(url_for("index", tab=request.form.get("tab", "schedule")))


@app.route("/calendar-nav", methods=["POST"])
def calendar_nav():
    if "user_id" not in session:
        return redirect(url_for("auth"))
    today = date.today()
    year = session.get("cal_year", today.year)
    month = session.get("cal_month", today.month)
    action = request.form.get("action")

    if action == "prev":
        month, year = (12, year - 1) if month == 1 else (month - 1, year)
    elif action == "next":
        month, year = (1, year + 1) if month == 12 else (month + 1, year)
    elif action == "today":
        year, month = today.year, today.month
    elif action in ("1", "2", "3"):
        session["num_months"] = int(action)

    session["cal_year"] = year
    session["cal_month"] = month
    return redirect(url_for("index", tab=request.form.get("tab", "schedule")))


@app.route("/add-tasks", methods=["POST"])
def add_tasks():
    if "user_id" not in session:
        return redirect(url_for("auth"))

    mode = request.form.get("mode", "exam")
    user_text = request.form.get("user_text", "").strip()

    if not user_text:
        flash("Please describe your deadlines first.", "error")
        return redirect(url_for("index", tab="add"))

    try:
        parsed = parse_user_input(user_text, mode=mode)
        for t in parsed:
            add_task(
                user_id=session["user_id"],
                mode=mode,
                title=t["title"],
                subject_or_event=t["subject_or_event"],
                deadline=t["deadline"],
                estimated_hours=t["estimated_hours"],
                priority=t["priority"],
            )
        flash(f"Added {len(parsed)} tasks under {mode.upper()} mode!", "success")
    except Exception as e:
        flash(f"Error parsing tasks: {e}", "error")

    return redirect(url_for("index", tab="schedule"))


@app.route("/toggle-task/<int:task_id>", methods=["POST"])
def toggle_task(task_id):
    if "user_id" not in session:
        return redirect(url_for("auth"))
    new_status = request.form.get("new_status", "completed")
    update_task_status(task_id, session["user_id"], new_status)
    return redirect(url_for("index", tab="tasks"))


@app.route("/delete-task/<int:task_id>", methods=["POST"])
def remove_task(task_id):
    if "user_id" not in session:
        return redirect(url_for("auth"))
    delete_task(task_id, session["user_id"])
    return redirect(url_for("index", tab="tasks"))


if __name__ == "__main__":
    app.run(debug=True)
