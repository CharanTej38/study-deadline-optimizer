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

# Initialize database on startup
init_db()

st.set_page_config(
    page_title="AI Study & Deadline Optimizer",
    page_icon="📅",
    layout="wide",
)

# Initialize session state for authentication
if "user_id" not in st.session_state:
    st.session_state.user_id = None
    st.session_state.user_email = None


def show_auth_screen():
    st.title("📅 AI Study & Deadline Optimizer")
    st.caption("Sign in to manage your exams, hackathons, and internal assessments.")

    login_tab, signup_tab = st.tabs(["Sign In", "Create Account"])

    with login_tab:
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign In", use_container_width=True)
            if submitted:
                uid = verify_user(email, password)
                if uid:
                    st.session_state.user_id = uid
                    st.session_state.user_email = email.strip().lower()
                    st.rerun()
                else:
                    st.error("Invalid email or password.")

    with signup_tab:
        with st.form("signup_form"):
            new_email = st.text_input("Email", key="signup_email")
            new_password = st.text_input("Password", type="password", key="signup_pass")
            confirm_password = st.text_input("Confirm Password", type="password")
            created = st.form_submit_button("Create Account", use_container_width=True)
            if created:
                if not new_email or not new_password:
                    st.warning("Please fill in both email and password.")
                elif new_password != confirm_password:
                    st.error("Passwords do not match.")
                elif create_user(new_email, new_password):
                    st.success("Account created! Switch to the Sign In tab to log in.")
                else:
                    st.error("An account with this email already exists.")


def show_dashboard():
    user_id = st.session_state.user_id

    # Sidebar: User info + Daily availability settings
    with st.sidebar:
        st.subheader("👤 Account")
        st.write(st.session_state.user_email)
        if st.button("Log Out", use_container_width=True):
            st.session_state.user_id = None
            st.session_state.user_email = None
            st.rerun()

        st.divider()
        st.subheader("⏱️ Daily Availability")
        weekday_hours = st.slider("Weekday study hours", 0.5, 10.0, 3.0, 0.5)
        weekend_hours = st.slider("Weekend study hours", 0.5, 14.0, 6.0, 0.5)

    st.title("📅 AI Study & Deadline Optimizer")

    tab_add, tab_schedule, tab_tasks = st.tabs([
        "✨ Add Deadlines (AI)",
        "🗓️ Master Schedule",
        "📋 Manage Tasks",
    ])

    # --- TAB 1: AI TASK PARSER ---
    with tab_add:
        st.subheader("Describe your upcoming exams, hackathons, or internals")
        mode = st.selectbox(
            "Select Planning Mode",
            options=["exam", "hackathon", "internal"],
            format_func=lambda m: {
                "exam": "📘 Exams",
                "hackathon": "🚀 Hackathons",
                "internal": "📝 Internal Assessments",
            }[m],
        )

        placeholders = {
            "exam": "e.g., I have a Cryptography exam on Jan 15 covering Modules 1, 2, and 3. Module 2 is tough.",
            "hackathon": "e.g., Unstop hackathon Round 1 PDF submission is on Jan 9. Need ideation, architecture, and pitch deck.",
            "internal": "e.g., DBMS Lab record due Jan 4 and OS quiz on Jan 6.",
        }

        user_text = st.text_area(
            "Enter your deadlines in plain English",
            placeholder=placeholders[mode],
            height=130,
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
                        st.success(f"Saved {len(parsed_tasks)} tasks under {mode.upper()} mode!")
                        st.dataframe(pd.DataFrame(parsed_tasks), use_container_width=True)
                    except Exception as e:
                        st.error(f"Error parsing tasks: {e}")

    # --- TAB 2: COMBINED / FILTERED SCHEDULE ---
    with tab_schedule:
        st.subheader("Optimized Schedule")
        view_mode = st.radio(
            "Schedule View",
            options=["combined", "exam", "hackathon", "internal"],
            horizontal=True,
            format_func=lambda m: {
                "combined": "🌐 Combined Master Schedule",
                "exam": "📘 Exams Only",
                "hackathon": "🚀 Hackathons Only",
                "internal": "📝 Internals Only",
            }[m],
        )

        all_tasks = get_user_tasks(user_id, mode=None if view_mode == "combined" else view_mode)
        pending_tasks = [t for t in all_tasks if t["status"] == "pending"]

        if not pending_tasks:
            st.info("No pending tasks to schedule. Add some in the 'Add Deadlines (AI)' tab!")
        else:
            result = generate_schedule(
                pending_tasks,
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
            )

    # --- TAB 3: MANAGE TASKS ---
    with tab_tasks:
        st.subheader("Your Saved Tasks")
        tasks = get_user_tasks(user_id)

        if not tasks:
            st.info("You don't have any saved tasks yet.")
        else:
            completed_count = sum(1 for t in tasks if t["status"] == "completed")
            st.progress(completed_count / len(tasks), text=f"Progress: {completed_count}/{len(tasks)} tasks completed")

            for t in tasks:
                col1, col2, col3, col4 = st.columns([4, 2, 1.5, 1])
                with col1:
                    badge = {"exam": "📘", "hackathon": "🚀", "internal": "📝"}.get(t["mode"], "📌")
                    label = f"{badge} **{t['title']}** ({t['subject_or_event']})"
                    if t["status"] == "completed":
                        st.markdown(f"~~{label}~~")
                    else:
                        st.markdown(label)
                with col2:
                    st.caption(f"Due: {t['deadline']} | {t['estimated_hours']}h | P{t['priority']}")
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