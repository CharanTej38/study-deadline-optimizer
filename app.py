import calendar
from datetime import date

import pandas as pd
import streamlit as st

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

init_db()

st.set_page_config(
    page_title="Study & Deadline Optimizer",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        [data-testid="stAppDeployButton"] {display: none;}
        .block-container {padding-top: 2rem; padding-bottom: 2rem;}

        /* Keep a slim vertical rail visible when the sidebar is collapsed */
        section[data-testid="stSidebar"][aria-expanded="false"] {
            transform: none !important;
            min-width: 46px !important;
            max-width: 46px !important;
            width: 46px !important;
            background-color: #111827 !important;
            border-right: 1px solid #1E293B !important;
            overflow: hidden !important;
        }

        /* Hide the sidebar's inner content while collapsed so only the clean rail shows */
        section[data-testid="stSidebar"][aria-expanded="false"] > div {
            opacity: 0;
            pointer-events: none;
        }

        /* Style the expand button as a small tab anchored to the rail's edge */
        [data-testid="stExpandSidebarButton"] {
            position: fixed !important;
            top: 16px !important;
            left: 34px !important;
            z-index: 999999 !important;
            background-color: #111827 !important;
            border: 1px solid #06B6D4 !important;
            border-radius: 6px !important;
            color: #06B6D4 !important;
            padding: 2px 4px !important;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.4);
        }

        /* Calendar styling */
        .cal-table {
            width: 100%;
            border-collapse: collapse;
            text-align: center;
            font-size: 0.82rem;
            margin-top: 0.4rem;
        }
        .cal-table th {
            color: #94A3B8;
            font-weight: 600;
            padding: 4px 0;
        }
        .cal-table td {
            padding: 5px 0;
            border-radius: 6px;
            color: #CBD5E1;
        }
        .cal-today {
            background-color: #06B6D4;
            color: #0B1120 !important;
            font-weight: 700;
        }
        .cal-busy {
            border: 1px solid #06B6D4;
            color: #38BDF8 !important;
            font-weight: 600;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

if "user_id" not in st.session_state:
    st.session_state.user_id = None
    st.session_state.user_email = None


def render_sidebar_calendar(scheduled_dates: set[str]):
    """Renders an interactive multi-month calendar in the sidebar."""
    today = date.today()

    if "cal_year" not in st.session_state:
        st.session_state.cal_year = today.year
        st.session_state.cal_month = today.month

    # Navigation controls (Prev / Today / Next)
    nav1, nav2, nav3 = st.columns([1, 2, 1])
    with nav1:
        if st.button("◀", key="cal_prev", use_container_width=True):
            if st.session_state.cal_month == 1:
                st.session_state.cal_month = 12
                st.session_state.cal_year -= 1
            else:
                st.session_state.cal_month -= 1
            st.rerun()
    with nav2:
        if st.button("Today", key="cal_today", use_container_width=True):
            st.session_state.cal_year = today.year
            st.session_state.cal_month = today.month
            st.rerun()
    with nav3:
        if st.button("▶", key="cal_next", use_container_width=True):
            if st.session_state.cal_month == 12:
                st.session_state.cal_month = 1
                st.session_state.cal_year += 1
            else:
                st.session_state.cal_month += 1
            st.rerun()

    # Selector for how many months to display at once
    num_months = st.radio(
        "Months to display",
        options=[1, 2, 3],
        horizontal=True,
        label_visibility="collapsed",
        format_func=lambda m: f"{m} Month{'s' if m > 1 else ''}",
    )

    cal = calendar.Calendar(firstweekday=0)
    html = ""

    for offset in range(num_months):
        total_months = (st.session_state.cal_year * 12 + (st.session_state.cal_month - 1)) + offset
        year = total_months // 12
        month = (total_months % 12) + 1

        month_days = cal.monthdayscalendar(year, month)
        month_title = date(year, month, 1).strftime("%B %Y")

        margin_top = "14px" if offset > 0 else "4px"
        html += f"<div style='font-weight:600; font-size:0.95rem; margin-top:{margin_top}; margin-bottom:4px;'>📆 {month_title}</div>"
        html += "<table class='cal-table'><tr><th>Mo</th><th>Tu</th><th>We</th><th>Th</th><th>Fr</th><th>Sa</th><th>Su</th></tr>"

        for week in month_days:
            html += "<tr>"
            for day in week:
                if day == 0:
                    html += "<td></td>"
                else:
                    curr = date(year, month, day)
                    if curr == today:
                        html += f"<td class='cal-today'>{day}</td>"
                    elif curr.isoformat() in scheduled_dates:
                        html += f"<td class='cal-busy'>{day}</td>"
                    else:
                        html += f"<td>{day}</td>"
            html += "</tr>"
        html += "</table>"

    html += (
        "<div style='font-size:0.72rem; color:#94A3B8; margin-top:8px;'>"
        "<span style='color:#06B6D4;'>■</span> Today &nbsp;&nbsp; "
        "<span style='border:1px solid #06B6D4; padding:0 4px; border-radius:3px; color:#38BDF8;'>□</span> Scheduled"
        "</div>"
    )
    st.markdown(html, unsafe_allow_html=True)


def show_auth_screen():
    st.markdown("<br>", unsafe_allow_html=True)
    _, center_col, _ = st.columns([1, 1.3, 1])

    with center_col:
        st.markdown(
            "<h1 style='text-align:center; margin-bottom:0;'>📅 Study Optimizer</h1>"
            "<p style='text-align:center; color:#94A3B8; margin-bottom:1.5rem;'>"
            "AI-powered planning for exams, hackathons, and internals."
            "</p>",
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            login_tab, signup_tab = st.tabs(["Sign In", "Create Account"])

            with login_tab:
                with st.form("login_form", border=False):
                    email = st.text_input("Email Address", placeholder="you@university.edu")
                    password = st.text_input("Password", type="password", placeholder="••••••••")
                    submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)
                    if submitted:
                        uid = verify_user(email, password)
                        if uid:
                            st.session_state.user_id = uid
                            st.session_state.user_email = email.strip().lower()
                            st.rerun()
                        else:
                            st.error("Invalid email or password.")

            with signup_tab:
                with st.form("signup_form", border=False):
                    new_email = st.text_input("Email Address", placeholder="you@university.edu", key="signup_email")
                    new_password = st.text_input("Password (min 6 chars)", type="password", placeholder="••••••••", key="signup_pass")
                    confirm_password = st.text_input("Confirm Password", type="password", placeholder="••••••••")
                    created = st.form_submit_button("Create Account", type="primary", use_container_width=True)
                    if created:
                        if "@" not in new_email or "." not in new_email:
                            st.warning("Please enter a valid email address.")
                        elif len(new_password) < 6:
                            st.warning("Password must be at least 6 characters long.")
                        elif new_password != confirm_password:
                            st.error("Passwords do not match.")
                        elif create_user(new_email, new_password):
                            st.success("Account created! Switch to Sign In to continue.")
                        else:
                            st.error("An account with this email already exists.")


def show_dashboard():
    user_id = st.session_state.user_id

    # Fetch tasks once for KPIs and sidebar calendar
    all_user_tasks = get_user_tasks(user_id)
    pending_all = [t for t in all_user_tasks if t["status"] == "pending"]

    # Sidebar: Account, Availability, and Calendar
    with st.sidebar:
        st.markdown(f"**👤 {st.session_state.user_email}**")
        if st.button("Log Out", use_container_width=True):
            st.session_state.user_id = None
            st.session_state.user_email = None
            st.rerun()

        st.divider()
        st.markdown("**⏱️ Daily Study Capacity**")
        weekday_hours = st.slider("Weekdays (hrs)", 0.5, 10.0, 2.5, 0.5)
        weekend_hours = st.slider("Weekends (hrs)", 0.5, 14.0, 5.0, 0.5)

        # Compute master schedule dates for the calendar highlight
        master_preview = generate_schedule(
            pending_all, mode="combined", weekday_hours=weekday_hours, weekend_hours=weekend_hours
        )
        scheduled_dates = {b["scheduled_date"] for b in master_preview["schedule"]}

        st.divider()
        render_sidebar_calendar(scheduled_dates)

    # Top Header & KPI Metrics
    st.title("Study & Deadline Optimizer")

    m1, m2, m3 = st.columns(3)
    total_hours = sum(t["estimated_hours"] for t in pending_all)
    next_deadline = pending_all[0]["deadline"] if pending_all else "None"

    with m1:
        with st.container(border=True):
            st.metric("Pending Tasks", len(pending_all))
    with m2:
        with st.container(border=True):
            st.metric("Total Hours Left", f"{total_hours:.1f}h")
    with m3:
        with st.container(border=True):
            st.metric("Next Deadline", next_deadline)

    st.markdown("<br>", unsafe_allow_html=True)

    tab_schedule, tab_add, tab_tasks = st.tabs([
        "🗓️ Master Schedule",
        "✨ Add Deadlines (AI)",
        "📋 Manage Tasks",
    ])

    # --- TAB 1: MASTER SCHEDULE ---
    with tab_schedule:
        view_mode = st.radio(
            "Filter View",
            options=["combined", "exam", "hackathon", "internal"],
            horizontal=True,
            label_visibility="collapsed",
            format_func=lambda m: {
                "combined": "🌐 Combined Master",
                "exam": "📘 Exams",
                "hackathon": "🚀 Hackathons",
                "internal": "📝 Internals",
            }[m],
        )

        filtered_pending = (
            pending_all if view_mode == "combined" else [t for t in pending_all if t["mode"] == view_mode]
        )

        if not filtered_pending:
            st.info("No pending tasks in this view. Head to **Add Deadlines (AI)** to create your plan.")
        else:
            result = generate_schedule(
                filtered_pending,
                mode=view_mode,
                weekday_hours=weekday_hours,
                weekend_hours=weekend_hours,
            )

            for warning in result["warnings"]:
                st.warning(warning)

            df_sched = pd.DataFrame(result["schedule"])
            df_sched["mode"] = df_sched["mode"].str.upper()

            st.dataframe(
                df_sched[["scheduled_date", "mode", "subject_or_event", "title", "allocated_hours", "deadline", "priority"]],
                use_container_width=True,
                hide_index=True,
                column_config={
                    "scheduled_date": st.column_config.TextColumn("Date"),
                    "mode": st.column_config.TextColumn("Category"),
                    "subject_or_event": st.column_config.TextColumn("Subject / Event"),
                    "title": st.column_config.TextColumn("Task"),
                    "allocated_hours": st.column_config.NumberColumn("Hours", format="%.1f h"),
                    "deadline": st.column_config.TextColumn("Due Date"),
                    "priority": st.column_config.NumberColumn("Priority", format="P%d"),
                },
            )

    # --- TAB 2: AI TASK PARSER ---
    with tab_add:
        with st.container(border=True):
            mode = st.selectbox(
                "Planning Mode",
                options=["exam", "hackathon", "internal"],
                format_func=lambda m: {
                    "exam": "📘 Exams",
                    "hackathon": "🚀 Hackathons",
                    "internal": "📝 Internal Assessments",
                }[m],
            )

            placeholders = {
                "exam": "e.g., Cryptography exam on Jan 15 covering Modules 1, 2, and 3. Module 2 is tough.",
                "hackathon": "e.g., Unstop hackathon Round 1 PDF due Jan 9. Need ideation, architecture, and pitch deck.",
                "internal": "e.g., DBMS Lab record due Jan 4 and OS quiz on Jan 6.",
            }

            user_text = st.text_area(
                "Describe your deadlines in plain English",
                placeholder=placeholders[mode],
                height=120,
            )

            if st.button("Parse & Save Tasks", type="primary"):
                if not user_text.strip():
                    st.warning("Please enter some details first.")
                else:
                    with st.spinner("Gemini is breaking down your deadlines..."):
                        try:
                            parsed_tasks = parse_user_input(user_text, mode=mode)
                            for t in parsed_tasks:
                                add_task(
                                    user_id=user_id,
                                    mode=mode,
                                    title=t["title"],
                                    subject_or_event=t["subject_or_event"],
                                    deadline=t["deadline"],
                                    estimated_hours=t["estimated_hours"],
                                    priority=t["priority"],
                                )
                            st.success(f"Added {len(parsed_tasks)} tasks under {mode.upper()} mode!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error parsing tasks: {e}")

    # --- TAB 3: MANAGE TASKS ---
    with tab_tasks:
        if not all_user_tasks:
            st.info("You don't have any saved tasks yet.")
        else:
            completed_count = sum(1 for t in all_user_tasks if t["status"] == "completed")
            st.progress(
                completed_count / len(all_user_tasks),
                text=f"Overall Progress: {completed_count} of {len(all_user_tasks)} tasks completed",
            )

            for t in all_user_tasks:
                with st.container(border=True):
                    col1, col2, col3, col4 = st.columns([4, 2.2, 1.2, 0.8])
                    with col1:
                        badge = {"exam": "📘", "hackathon": "🚀", "internal": "📝"}.get(t["mode"], "📌")
                        label = f"{badge} **{t['title']}** — {t['subject_or_event']}"
                        st.markdown(f"~~{label}~~" if t["status"] == "completed" else label)
                    with col2:
                        st.caption(f"Due: {t['deadline']}  •  {t['estimated_hours']}h  •  P{t['priority']}")
                    with col3:
                        is_done = t["status"] == "completed"
                        if st.button("Undo" if is_done else "Done", key=f"toggle_{t['id']}", use_container_width=True):
                            update_task_status(t["id"], user_id, "pending" if is_done else "completed")
                            st.rerun()
                    with col4:
                        if st.button("🗑️", key=f"del_{t['id']}", use_container_width=True):
                            delete_task(t["id"], user_id)
                            st.rerun()


if st.session_state.user_id is None:
    show_auth_screen()
else:
    show_dashboard()
