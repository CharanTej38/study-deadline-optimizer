import heapq
from datetime import date, timedelta
from typing import Literal


MODE_WEIGHT = {
    "exam": 1,
    "hackathon": 2,
    "internal": 3,
}


def generate_schedule(
    tasks: list[dict],
    mode: Literal["exam", "hackathon", "internal", "combined"] = "combined",
    weekday_hours: float = 3.0,
    weekend_hours: float = 6.0,
    start_date: date | None = None,
) -> dict:
    """
    Uses a Min-Heap (Priority Queue) + Greedy allocation to map tasks into daily blocks.
    Supports individual modes or 'combined' master scheduling across all categories.
    """
    if not tasks:
        return {"schedule": [], "warnings": ["No tasks provided to schedule."]}

    today = start_date or date.today()
    heap = []

    for idx, task in enumerate(tasks):
        deadline_dt = date.fromisoformat(task["deadline"])
        priority = task.get("priority", 3)
        task_mode = task.get("mode", "internal")

        if mode == "combined":
            # Earliest deadline first -> highest priority -> exam > hackathon > internal
            score = (deadline_dt, priority, MODE_WEIGHT.get(task_mode, 3), idx)
        elif mode == "exam":
            score = (deadline_dt, priority, idx)
        elif mode == "hackathon":
            score = (deadline_dt, idx, priority)
        else:  # internal
            score = (deadline_dt, task["estimated_hours"], idx)

        heapq.heappush(heap, (score, task))

    schedule_blocks = []
    warnings = []
    daily_remaining = {}

    def get_day_capacity(d: date) -> float:
        if d not in daily_remaining:
            daily_remaining[d] = weekend_hours if d.weekday() >= 5 else weekday_hours
        return daily_remaining[d]

    while heap:
        _, task = heapq.heappop(heap)
        hours_needed = float(task["estimated_hours"])
        deadline_dt = date.fromisoformat(task["deadline"])

        day_cursor = today
        while hours_needed > 0:
            available = get_day_capacity(day_cursor)
            if available > 0:
                alloc = min(hours_needed, available)
                schedule_blocks.append({
                    "scheduled_date": day_cursor.isoformat(),
                    "mode": task.get("mode", mode),
                    "title": task["title"],
                    "subject_or_event": task["subject_or_event"],
                    "allocated_hours": round(alloc, 2),
                    "deadline": task["deadline"],
                    "priority": task.get("priority", 3),
                })
                daily_remaining[day_cursor] = round(available - alloc, 2)
                hours_needed = round(hours_needed - alloc, 2)

            if hours_needed > 0:
                day_cursor += timedelta(days=1)

        if day_cursor > deadline_dt:
            warnings.append(
                f"'{task['title']}' ({task.get('mode', mode)}) finishes on {day_cursor.isoformat()}, "
                f"past its {task['deadline']} deadline. Consider increasing daily hours."
            )

    schedule_blocks.sort(key=lambda b: (b["scheduled_date"], MODE_WEIGHT.get(b["mode"], 3)))
    return {"schedule": schedule_blocks, "warnings": warnings}


if __name__ == "__main__":
    sample_tasks = [
        {"mode": "internal", "title": "Submit DBMS Lab Record", "subject_or_event": "DBMS Lab", "deadline": "2027-01-04", "estimated_hours": 2.0, "priority": 2},
        {"mode": "hackathon", "title": "Build Round 1 Pitch PDF", "subject_or_event": "Unstop Hackathon", "deadline": "2027-01-09", "estimated_hours": 4.0, "priority": 1},
        {"mode": "exam", "title": "Study Module 2 (Hard)", "subject_or_event": "Cryptography", "deadline": "2027-01-12", "estimated_hours": 5.0, "priority": 1},
        {"mode": "exam", "title": "Revision and Mock Test", "subject_or_event": "Cryptography", "deadline": "2027-01-14", "estimated_hours": 4.0, "priority": 1},
    ]

    result = generate_schedule(sample_tasks, mode="combined", weekday_hours=2.5, weekend_hours=5.0)
    print("Combined Master Schedule:")
    for block in result["schedule"]:
        print(f"  {block['scheduled_date']} | [{block['mode'].upper():9}] | {block['allocated_hours']}h | {block['title']}")
    if result["warnings"]:
        print("\nWarnings:")
        for w in result["warnings"]:
            print("  -", w)
