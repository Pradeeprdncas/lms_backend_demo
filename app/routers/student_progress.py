from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.classroom import Classroom
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.instructor_enrollment import InstructorEnrollment
from app.models.user import User
from app.routers.enrollments import _progress_for_enrollment
from app.utils.security import get_current_user

router = APIRouter(prefix="/students", tags=["Student Progress"])


def _can_view_student(db: Session, current_user: dict, student_user_id: int) -> bool:
    if current_user.get("role") == "admin":
        return True
    if current_user.get("role") == "student":
        return current_user.get("user_id") == student_user_id
    if current_user.get("role") == "instructor":
        return db.query(Enrollment).join(
            InstructorEnrollment,
            InstructorEnrollment.classroom_id == Enrollment.classroom_id
        ).filter(
            Enrollment.user_id == student_user_id,
            InstructorEnrollment.user_id == current_user.get("user_id")
        ).first() is not None
    return False


def _student_progress(db: Session, student: User, current_user: dict):
    if not _can_view_student(db, current_user, student.id):
        raise HTTPException(status_code=403, detail="Not authorized to view this student's progress")

    rows = db.query(Enrollment, Classroom, Course).join(
        Classroom,
        Classroom.id == Enrollment.classroom_id
    ).join(
        Course,
        Course.id == Classroom.course_id
    ).filter(
        Enrollment.user_id == student.id
    )

    if current_user.get("role") == "instructor":
        rows = rows.join(
            InstructorEnrollment,
            InstructorEnrollment.classroom_id == Classroom.id
        ).filter(
            InstructorEnrollment.user_id == current_user.get("user_id")
        )

    progress = [
        _progress_for_enrollment(db, enrollment, classroom, course)
        for enrollment, classroom, course in rows.all()
    ]

    average_progress = 0
    if progress:
        average_progress = round(
            sum(item["progress_percent"] or 0 for item in progress) / len(progress),
            1
        )

    return {
        "student": {
            "user_id": student.id,
            "student_id": student.student_id,
            "name": student.name,
            "email": student.email,
        },
        "average_progress_percent": average_progress,
        "enrollments": progress,
    }


@router.get("/me/progress")
def get_my_progress(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") != "student":
        raise HTTPException(status_code=403, detail="Student access required")

    student = db.query(User).filter(
        User.id == current_user.get("user_id"),
        User.role == "student"
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    return _student_progress(db, student, current_user)


@router.get("/{student_user_id}/progress")
def get_student_progress(
    student_user_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    student = db.query(User).filter(
        User.id == student_user_id,
        User.role == "student"
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    return _student_progress(db, student, current_user)
