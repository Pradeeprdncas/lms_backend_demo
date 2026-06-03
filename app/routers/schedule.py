# app/routers/schedule.py

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.database import get_db
from app.models.schedule import CourseSchedule
from app.models.session import ClassSession
from app.utils.security import get_current_user


from app.models.classroom import Classroom
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.instructor_enrollment import InstructorEnrollment

router = APIRouter(prefix="/schedule", tags=["Schedule"])

IST = ZoneInfo("Asia/Kolkata")

# Day-name → weekday number (Monday=0 … Sunday=6)
DAY_MAP = {
    "mon": "monday",
    "tue": "tuesday",
    "wed": "wednesday",
    "thu": "thursday",
    "fri": "friday",
    "sat": "saturday",
    "sun": "sunday"
}

DAY_TO_NUM = {
    "mon": 0,
    "tue": 1,
    "wed": 2,
    "thu": 3,
    "fri": 4,
    "sat": 5,
    "sun": 6
}



# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------
class ScheduleEntry(BaseModel):
    day_of_week: str          # "monday", "wednesday", etc.
    session_type: str         # "class" or "doubt_clearing"
    start_time: str           # "09:00"
    end_time: str             # "10:00"
    instructor_name: Optional[str] = None


class SetScheduleRequest(BaseModel):
    course_id: int
    batch_name: str
    entries: List[ScheduleEntry]


# ---------------------------------------------------------------------------
# POST /schedule/set  — instructor sets the weekly timetable
# ---------------------------------------------------------------------------
#
# -------------------------------------------------------------------
# GET /schedule/upcoming  — returns next 3 upcoming scheduled sessions
# ---------------------------------------------------------------------------
@router.get("/upcoming")
def get_upcoming_schedule(
    course_id: int,
    batch_name: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    # Fetch the stored weekly schedule
    schedule_rows = db.query(CourseSchedule).filter(
        CourseSchedule.course_id == course_id,
        CourseSchedule.batch_name == batch_name
    ).all()

    if not schedule_rows:
        return []
    day_schedule = {}

    for row in schedule_rows:

        day_num = DAY_TO_NUM.get(
            row.day_of_week.lower()
        )

        if day_num is not None:
            day_schedule[day_num] = row
    # Build a lookup: weekday_number → schedule row
    # (supports multiple entries on the same day if needed)
    day_schedule: dict[int, CourseSchedule] = {}
    for row in schedule_rows:
        weekday = DAY_MAP.get(row.day_of_week.lower())
        if weekday is not None:
            day_schedule[weekday] = row

    # Current date & time in IST
    now_ist = datetime.now(IST)
    today = now_ist.date()

    upcoming = []
    check_date = today

    # Walk forward up to 28 days to find 3 upcoming scheduled days
    for _ in range(28):
        weekday = check_date.weekday()   # Monday=0, Sunday=6
        if weekday in day_schedule:
            row = day_schedule[weekday]

            # Parse start_time to see if today's slot is still in the future
            try:
                hour, minute = map(int, row.start_time.split(":"))
                slot_start_ist = datetime(
                    check_date.year, check_date.month, check_date.day,
                    hour, minute,
                    tzinfo=IST
                )
            except Exception:
                slot_start_ist = None

            # Skip if the slot has already started today (treat it as past)
            if check_date == today and slot_start_ist and now_ist >= slot_start_ist:
                check_date += timedelta(days=1)
                continue

            # Check if a live session exists for this date
            live_session = (
                db.query(ClassSession)
                .join(
                    Classroom,
                    Classroom.id == ClassSession.classroom_id
                )
                .filter(
                    Classroom.course_id == course_id,
                    Classroom.batch_name == batch_name,
                    ClassSession.status == "live"
                )
                .first()
            )

            # Only attach join_url if the live session's start_time is today
            is_live = False
            join_url = None
            if live_session and live_session.start_time:
                session_date = live_session.start_time.date()
                if session_date == check_date:
                    is_live = True
                    is_instructor = current_user.get("role") == "instructor"
                    join_url = live_session.host_url if is_instructor else live_session.join_url

            upcoming.append({
                "course_id": course_id,
                "batch_name": batch_name,
                "date": str(check_date),
                "day": check_date.strftime("%A"),        # e.g. "Monday"
                "session_type": row.session_type,        # "class" | "doubt_clearing"
                "start_time": row.start_time,
                "end_time": row.end_time,
                "instructor_name": row.instructor_name,
                "is_live": is_live,
                "join_url": join_url,
            })

            if len(upcoming) == 3:
                break

        check_date += timedelta(days=1)

    return upcoming


# ---------------------------------------------------------------------------
# GET /schedule/  — view the current weekly timetable for a course+batch
# ---------------------------------------------------------------------------
@router.get("/")
def get_schedule(
    course_id: int,
    batch_name: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    rows = (
        db.query(CourseSchedule)
        .filter(
            CourseSchedule.course_id == course_id,
            CourseSchedule.batch_name == batch_name
        )
        .order_by(CourseSchedule.id)
        .all()
    )

    return {
        "course_id": course_id,
        "batch_name": batch_name,
        "total_days": len(rows),
        "schedule": [
            {
                "id": row.id,
                "day": row.day_of_week,
                "topic": row.topic,
                "session_type": row.session_type,
                "start_time": row.start_time,
                "end_time": row.end_time,
                "start_date": (
                    row.start_date.isoformat()
                    if row.start_date
                    else None
                ),
                "instructor_name": row.instructor_name
            }
            for row in rows
        ]
    }



@router.delete("/{schedule_id}")
def delete_schedule(
    schedule_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Only admins can delete schedules"
        )

    schedule = (
        db.query(CourseSchedule)
        .filter(
            CourseSchedule.id == schedule_id
        )
        .first()
    )

    if not schedule:
        raise HTTPException(
            status_code=404,
            detail="Schedule not found"
        )

    db.delete(schedule)

    db.commit()

    return {
        "message": "Schedule deleted successfully"
    }




@router.get("/dashboard")
def dashboard_schedule(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    role = current_user["role"]

    result = []

    if role == "admin":

        schedules = db.query(CourseSchedule).all()

    elif role == "instructor":

        classroom_ids = (
            db.query(InstructorEnrollment.classroom_id)
            .filter(
                InstructorEnrollment.user_id ==
                current_user["user_id"]
            )
            .all()
        )

        classroom_ids = [c[0] for c in classroom_ids]

        classrooms = db.query(Classroom).filter(
            Classroom.id.in_(classroom_ids)
        ).all()

        batch_names = [
            c.batch_name
            for c in classrooms
        ]

        schedules = db.query(CourseSchedule).filter(
            CourseSchedule.batch_name.in_(batch_names)
        ).all()

    else:

        classroom_ids = (
            db.query(Enrollment.classroom_id)
            .filter(
                Enrollment.user_id ==
                current_user["user_id"]
            )
            .all()
        )

        classroom_ids = [c[0] for c in classroom_ids]

        classrooms = db.query(Classroom).filter(
            Classroom.id.in_(classroom_ids)
        ).all()

        batch_names = [
            c.batch_name
            for c in classrooms
        ]

        schedules = db.query(CourseSchedule).filter(
            CourseSchedule.batch_name.in_(batch_names)
        ).all()

    return [
        {
            "id": s.id,
            "course_id": s.course_id,
            "batch_name": s.batch_name,
            "day": s.day_of_week,
            "topic": s.topic,
            "start_time": s.start_time,
            "end_time": s.end_time,
            "session_type": s.session_type
        }
        for s in schedules
    ]



@router.get("/admin")
def admin_schedule_dashboard(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin only"
        )

    schedules = (
        db.query(CourseSchedule)
        .order_by(CourseSchedule.id.desc())
        .all()
    )

    return [
        {
            "schedule_id": s.id,
            "course_id": s.course_id,
            "batch_name": s.batch_name,
            "day": s.day_of_week,
            "topic": s.topic,
            "session_type": s.session_type,
            "start_time": s.start_time,
            "end_time": s.end_time,
            "instructor_name": s.instructor_name
        }
        for s in schedules
    ]

@router.get("/instructor")
def instructor_schedule_dashboard(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "instructor":
        raise HTTPException(
            status_code=403,
            detail="Instructor only"
        )

    classrooms = (
        db.query(Classroom)
        .join(
            InstructorEnrollment,
            InstructorEnrollment.classroom_id == Classroom.id
        )
        .filter(
            InstructorEnrollment.user_id ==
            current_user["user_id"]
        )
        .all()
    )

    batch_names = [
        c.batch_name
        for c in classrooms
    ]

    schedules = (
        db.query(CourseSchedule)
        .filter(
            CourseSchedule.batch_name.in_(batch_names)
        )
        .all()
    )

    return [
        {
            "schedule_id": s.id,
            "course_id": s.course_id,
            "batch_name": s.batch_name,
            "day": s.day_of_week,
            "topic": s.topic,
            "session_type": s.session_type,
            "start_time": s.start_time,
            "end_time": s.end_time
        }
        for s in schedules
    ]

@router.get("/student")
def student_schedule_dashboard(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "student":
        raise HTTPException(
            status_code=403,
            detail="Student only"
        )

    classrooms = (
        db.query(Classroom)
        .join(
            Enrollment,
            Enrollment.classroom_id == Classroom.id
        )
        .filter(
            Enrollment.user_id ==
            current_user["user_id"]
        )
        .all()
    )

    batch_names = [
        c.batch_name
        for c in classrooms
    ]

    schedules = (
        db.query(CourseSchedule)
        .filter(
            CourseSchedule.batch_name.in_(batch_names)
        )
        .all()
    )

    return [
        {
            "schedule_id": s.id,
            "course_id": s.course_id,
            "batch_name": s.batch_name,
            "day": s.day_of_week,
            "topic": s.topic,
            "session_type": s.session_type,
            "start_time": s.start_time,
            "end_time": s.end_time,
            "instructor_name": s.instructor_name
        }
        for s in schedules
    ]

@router.get("/live")
def live_sessions(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    role = current_user["role"]

    query = (
        db.query(
            ClassSession,
            Classroom
        )
        .join(
            Classroom,
            Classroom.id ==
            ClassSession.classroom_id
        )
        .filter(
            ClassSession.status == "live"
        )
    )

    if role == "student":

        classroom_ids = [
            x[0]
            for x in db.query(
                Enrollment.classroom_id
            ).filter(
                Enrollment.user_id ==
                current_user["user_id"]
            ).all()
        ]

        query = query.filter(
            Classroom.id.in_(classroom_ids)
        )

    elif role == "instructor":

        classroom_ids = [
            x[0]
            for x in db.query(
                InstructorEnrollment.classroom_id
            ).filter(
                InstructorEnrollment.user_id ==
                current_user["user_id"]
            ).all()
        ]

        query = query.filter(
            Classroom.id.in_(classroom_ids)
        )

    sessions = query.all()

    return [
        {
            "session_id": session.id,
            "classroom_id": classroom.id,
            "batch_name": classroom.batch_name,
            "status": session.status,
            "started_at": session.start_time,
            "join_url": (
                session.host_url
                if role == "instructor"
                else session.join_url
            )
        }
        for session, classroom in sessions
    ]

@router.get("/upcoming-classes")
def upcoming_classes(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    enrollments = db.query(
        Enrollment
    ).filter(
        Enrollment.user_id == current_user["user_id"]
    ).all()

    classroom_ids = [
        e.classroom_id
        for e in enrollments
    ]

    sessions = db.query(
        ClassSession
    ).filter(
        ClassSession.classroom_id.in_(classroom_ids),
        ClassSession.start_time >= datetime.utcnow()
    ).order_by(
        ClassSession.start_time.asc()
    ).all()

    response = []

    for session in sessions:

        classroom = db.query(Classroom).filter(
            Classroom.id == session.classroom_id
        ).first()

        course = db.query(Course).filter(
            Course.id == classroom.course_id
        ).first()

        response.append({
            "session_id": session.id,

            "course_name": course.name,

            "batch_name": classroom.batch_name,

            "start_time": session.start_time,

            "end_time": session.end_time,

            "join_url": session.join_url
        })

    return response