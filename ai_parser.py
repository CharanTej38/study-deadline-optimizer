import os
from datetime import date
from typing import Literal
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()


class ParsedTask(BaseModel):
    title: str = Field(description="Short, actionable task name")
    subject_or_event: str = Field(description="Course name, hackathon name, or assessment name")
    deadline: str = Field(description="Due date in YYYY-MM-DD format")
    estimated_hours: float = Field(description="Realistic hours needed (e.g., 1.5, 2.0, 4.0)")
    priority: int = Field(ge=1, le=5, description="1 = highest urgency/difficulty, 5 = lowest")


class TaskPlan(BaseModel):
    tasks: list[ParsedTask]


def parse_user_input(user_text: str, mode: Literal["exam", "hackathon", "internal"]) -> list[dict]:
    """Uses Gemini with Structured Outputs to extract tasks from plain English."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not found in .env file.")

    client = genai.Client(api_key=api_key)
    today_str = date.today().isoformat()

    mode_guidance = {
        "exam": "Break syllabus modules into study tasks and include a dedicated revision/mock-test task 1-2 days before the exam.",
        "hackathon": "Break the project into sprint milestones: Ideation, Architecture/DB, Core MVP, Pitch/Submission, and Testing.",
        "internal": "Break assignments, lab records, and quizzes into focused, short tasks ordered by urgency.",
    }

    prompt = f"""
    Today's date is {today_str}.
    Planning Mode: {mode.upper()}
    Guidance: {mode_guidance[mode]}

    Extract a structured list of actionable tasks from the student's input below.
    If a deadline mentions a day without a year, assume the next upcoming date from {today_str}.

    Student input:
    {user_text}
    """

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=TaskPlan,
        ),
    )

    plan = TaskPlan.model_validate_json(response.text)
    return [task.model_dump() for task in plan.tasks]


if __name__ == "__main__":
    sample_input = (
        "I have a Cryptography exam on Jan 15 covering Modules 1, 2, and 3. "
        "Module 2 is really tough for me."
    )
    tasks = parse_user_input(sample_input, mode="exam")
    print(f"Extracted {len(tasks)} tasks:\n")
    for t in tasks:
        print(t)
