from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.assignment import Assignment, AssignmentSubmission
from app.models.attendance import SessionParticipant
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.module import Module
from app.models.session import ClassSession
from app.models.test import Test, TestSubmission
from app.utils.security import get_current_user

from app.models.classroom import Classroom


router = APIRouter(prefix="/student", tags=["Student APIs"])


def require_student(current_user: dict):
    if current_user.get("role") != "student":
        raise HTTPException(status_code=403, detail="Student access required.")


def get_student_enrollments(db: Session, user_id: int):
    return (
        db.query(Enrollment)
        .filter(
            Enrollment.user_id == user_id,
            Enrollment.status == "ongoing",
        )
        .all()
    )


def format_date(dt: Optional[datetime]):
    return dt.isoformat() if dt else None


def assignment_status(assignment: Assignment, submission: Optional[AssignmentSubmission]):
    if submission and submission.status in ("submitted", "graded"):
        return submission.status
    if assignment.due_date and assignment.due_date < datetime.utcnow():
        return "overdue"
    return "pending"

@router.get("/dashboard")
def student_dashboard(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["user_id"]

    student = db.query(User).filter(
        User.id == user_id
    ).first()

    enrollments = db.query(
        Enrollment
    ).filter(
        Enrollment.user_id == user_id
    ).all()

    total_courses = len(enrollments)

    completed_courses = len([
        e for e in enrollments
        if e.status == "completed"
    ])

    ongoing_courses = len([
        e for e in enrollments
        if e.status == "ongoing"
    ])

    avg_progress = 0

    if enrollments:
        avg_progress = round(
            sum(
                e.progress_percent
                for e in enrollments
            ) / len(enrollments)
        )

    next_class = None

    upcoming = (
        db.query(ClassSession)
        .join(
            Classroom,
            Classroom.id == ClassSession.classroom_id
        )
        .join(
            Enrollment,
            Enrollment.classroom_id == Classroom.id
        )
        .filter(
            Enrollment.user_id == user_id,
            ClassSession.start_time >= datetime.utcnow()
        )
        .order_by(
            ClassSession.start_time.asc()
        )
        .first()
    )

    if upcoming:

        classroom = db.query(Classroom).filter(
            Classroom.id == upcoming.classroom_id
        ).first()

        course = db.query(Course).filter(
            Course.id == classroom.course_id
        ).first()

        next_class = {
            "course_name": course.name,
            "batch_name": classroom.batch_name,
            "start_time": upcoming.start_time
        }

    return {
        "student": {
            "id": student.id,
            "name": student.name,
            "student_id": student.student_id
        },

        "stats": {
            "total_courses": total_courses,
            "average_progress": avg_progress,
            "completed_courses": completed_courses,
            "ongoing_courses": ongoing_courses
        },

        "next_class": next_class
    }

@router.get("/materials")
def student_materials(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_student(current_user)
    enrollments = get_student_enrollments(db, current_user["user_id"])

    materials = []
    for en in enrollments:
        course = db.query(Course).filter(Course.id == en.course_id).first()
        if not course:
            continue

        modules = (
            db.query(Module)
            .filter(
                Module.course_id == en.course_id,
                (Module.batch_name == en.batch_name) | (Module.batch_name == None),
            )
            .order_by(Module.order)
            .all()
        )

        materials.append({
            "course_id": course.id,
            "course_name": course.name,
            "batch_name": en.batch_name,
            "modules": [
                {
                    "module_id": module.id,
                    "module_name": module.title,
                    "order": module.order,
                    "status": module.status,
                    "chapters": [
                        {
                            "chapter_id": chapter.id,
                            "chapter_name": chapter.title,
                            "order": chapter.order,
                        }
                        for chapter in module.chapters
                    ],
                }
                for module in modules
            ],
        })

    return materials


@router.get("/assignments")
def student_assignments(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_student(current_user)
    user_id = current_user["user_id"]
    enrollments = get_student_enrollments(db, user_id)

    submissions = (
        db.query(AssignmentSubmission)
        .filter(AssignmentSubmission.student_user_id == user_id)
        .all()
    )
    submission_map = {submission.assignment_id: submission for submission in submissions}

    items = []
    for en in enrollments:
        course = db.query(Course).filter(Course.id == en.course_id).first()
        assignments = (
            db.query(Assignment)
            .filter(
                Assignment.course_id == en.course_id,
                Assignment.batch_name == en.batch_name,
            )
            .order_by(Assignment.created_at.desc())
            .all()
        )

        for assignment in assignments:
            submission = submission_map.get(assignment.id)
            items.append({
                "assignment_id": assignment.id,
                "course_id": assignment.course_id,
                "course_name": course.name if course else None,
                "batch_name": assignment.batch_name,
                "module_name": assignment.module_name,
                "title": assignment.title,
                "description": assignment.description,
                "objective": assignment.objective,
                "expected_outcome": assignment.expected_outcome,
                "due_date": format_date(assignment.due_date),
                "status": assignment_status(assignment, submission),
                "submission_id": submission.id if submission else None,
                "grade": submission.grade if submission else None,
                "feedback": submission.feedback if submission else None,
            })

    return items


@router.get("/tests")
def student_tests(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_student(current_user)
    user_id = current_user["user_id"]
    enrollments = get_student_enrollments(db, user_id)

    submissions = (
        db.query(TestSubmission)
        .filter(TestSubmission.student_user_id == user_id)
        .all()
    )
    submission_map = {submission.test_id: submission for submission in submissions}

    items = []
    for en in enrollments:
        course = db.query(Course).filter(Course.id == en.course_id).first()
        tests = (
            db.query(Test)
            .filter(
                Test.course_id == en.course_id,
                Test.batch_name == en.batch_name,
            )
            .order_by(Test.start_time.asc())
            .all()
        )

        for test in tests:
            submission = submission_map.get(test.id)
            items.append({
                "test_id": test.id,
                "course_id": test.course_id,
                "course_name": course.name if course else None,
                "batch_name": test.batch_name,
                "module_name": test.module_name,
                "title": test.title,
                "description": test.description,
                "start_time": format_date(test.start_time),
                "end_time": format_date(test.end_time),
                "status": submission.status if submission else "not_started",
                "submission_id": submission.id if submission else None,
                "score": submission.score if submission else None,
                "is_passed": submission.is_passed if submission else None,
            })

    return items


@router.get("/certificates")
def student_certificates(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_student(current_user)
    user_id = current_user["user_id"]

    passed_submissions = (
        db.query(TestSubmission, Test, Course)
        .join(Test, Test.id == TestSubmission.test_id)
        .join(Course, Course.id == Test.course_id)
        .filter(
            TestSubmission.student_user_id == user_id,
            TestSubmission.is_passed == True,
        )
        .all()
    )

    return [
        {
            "certificate_id": f"TEST-{test.id}-USER-{user_id}",
            "test_id": test.id,
            "course_id": course.id,
            "course_name": course.name,
            "title": test.title,
            "issued_at": format_date(submission.submitted_at),
            "score": submission.score,
        }
        for submission, test, course in passed_submissions
    ]



@router.get("/courses")
def my_courses(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    enrollments = db.query(
        Enrollment
    ).filter(
        Enrollment.user_id == current_user["user_id"]
    ).all()

    response = []

    for enrollment in enrollments:

        classroom = db.query(Classroom).filter(
            Classroom.id == enrollment.classroom_id
        ).first()

        course = db.query(Course).filter(
            Course.id == classroom.course_id
        ).first()

        next_session = (
            db.query(ClassSession)
            .filter(
                ClassSession.classroom_id == classroom.id,
                ClassSession.start_time >= datetime.utcnow()
            )
            .order_by(
                ClassSession.start_time.asc()
            )
            .first()
        )

        response.append({
            "course_id": course.id,
            "course_name": course.name,

            "classroom_id": classroom.id,
            "batch_name": classroom.batch_name,

            "progress": enrollment.progress_percent,
            "status": enrollment.status,

            "instructor": classroom.instructor_name,

            "next_session":
                next_session.start_time
                if next_session
                else None
        })

    return response





@router.get("/course/{classroom_id}")
def student_course_details(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    enrollment = db.query(
        Enrollment
    ).filter(
        Enrollment.classroom_id == classroom_id,
        Enrollment.user_id == current_user["user_id"]
    ).first()

    if not enrollment:
        raise HTTPException(
            status_code=403,
            detail="Not enrolled in this classroom"
        )

    classroom = db.query(Classroom).filter(
        Classroom.id == classroom_id
    ).first()

    course = db.query(Course).filter(
        Course.id == classroom.course_id
    ).first()

    return {
        "course": {
            "id": course.id,
            "name": course.name,
            "description": course.description,
            "duration_months": course.duration_months
        },

        "batch": {
            "id": classroom.id,
            "batch_name": classroom.batch_name,
            "instructor": classroom.instructor_name
        },

        "progress": enrollment.progress_percent,

        "stats": {
            "status": enrollment.status
        }
    }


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

    

@router.get("/attendance")
def my_attendance(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    records = (
        db.query(SessionParticipant)
        .filter(
            SessionParticipant.user_id ==
            current_user["user_id"]
        )
        .all()
    )

    total = len(records)

    present = len(
        [r for r in records if r.status == "present"]
    )

    absent = len(
        [r for r in records if r.status == "absent"]
    )

    percentage = (
        round((present / total) * 100, 2)
        if total > 0
        else 0
    )

    return {
        "total_sessions": total,
        "present": present,
        "absent": absent,
        "attendance_percentage": percentage
    }