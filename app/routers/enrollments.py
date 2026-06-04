from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.assignment import Assignment, AssignmentSubmission
from app.models.attendance import SessionParticipant
from app.models.classroom import Classroom
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.instructor_enrollment import InstructorEnrollment
from app.models.session import ClassSession
from app.models.test import Test, TestSubmission
from app.models.user import User
from app.utils.security import get_current_user

router = APIRouter(prefix="/enrollments", tags=["Enrollments"])


class EnrollmentUpdate(BaseModel):
    status: str | None = Field(default=None, max_length=50)
    progress_percent: int | None = Field(default=None, ge=0, le=100)


class TransferStudentRequest(BaseModel):
    classroom_id: int


def _require_staff(current_user: dict):
    if current_user.get("role") not in ["admin", "instructor"]:
        raise HTTPException(status_code=403, detail="Admin or instructor access required")


def _can_access_classroom(db: Session, current_user: dict, classroom_id: int) -> bool:
    role = current_user.get("role")
    if role == "admin":
        return True
    if role == "instructor":
        return db.query(InstructorEnrollment).filter(
            InstructorEnrollment.user_id == current_user.get("user_id"),
            InstructorEnrollment.classroom_id == classroom_id
        ).first() is not None
    return False


def _enrollment_payload(enrollment: Enrollment, student: User, classroom: Classroom, course: Course):
    return {
        "enrollment_id": enrollment.id,
        "user_id": student.id,
        "student_id": student.student_id,
        "student_name": student.name,
        "email": student.email,
        "classroom_id": classroom.id,
        "course_id": course.id,
        "course_code": course.course_code,
        "course_name": course.name,
        "batch_name": classroom.batch_name,
        "room_name": classroom.room_name,
        "progress_percent": enrollment.progress_percent,
        "status": enrollment.status,
    }


def _get_enrollment_row(db: Session, enrollment_id: int):
    row = db.query(Enrollment, User, Classroom, Course).join(
        User,
        User.id == Enrollment.user_id
    ).join(
        Classroom,
        Classroom.id == Enrollment.classroom_id
    ).join(
        Course,
        Course.id == Classroom.course_id
    ).filter(
        Enrollment.id == enrollment_id
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Enrollment not found")
    return row


def _progress_for_enrollment(db: Session, enrollment: Enrollment, classroom: Classroom, course: Course):
    session_ids = [
        row.id
        for row in db.query(ClassSession.id).filter(
            ClassSession.classroom_id == classroom.id
        ).all()
    ]
    total_sessions = len(session_ids)
    attended_sessions = 0
    if session_ids:
        attended_sessions = db.query(SessionParticipant).filter(
            SessionParticipant.user_id == enrollment.user_id,
            SessionParticipant.session_id.in_(session_ids),
            SessionParticipant.status == "present"
        ).count()

    assignments = db.query(Assignment).filter(
        Assignment.course_id == course.id,
        Assignment.batch_name == classroom.batch_name
    ).all()
    assignment_ids = [assignment.id for assignment in assignments]
    completed_assignments = 0
    if assignment_ids:
        completed_assignments = db.query(AssignmentSubmission).filter(
            AssignmentSubmission.student_user_id == enrollment.user_id,
            AssignmentSubmission.assignment_id.in_(assignment_ids),
            AssignmentSubmission.status.in_(["submitted", "graded"])
        ).count()

    tests = db.query(Test).filter(
        Test.course_id == course.id,
        Test.batch_name == classroom.batch_name
    ).all()
    test_ids = [test.id for test in tests]
    submitted_tests = 0
    average_score = None
    if test_ids:
        submissions = db.query(TestSubmission).filter(
            TestSubmission.student_user_id == enrollment.user_id,
            TestSubmission.test_id.in_(test_ids),
            TestSubmission.status == "submitted"
        ).all()
        submitted_tests = len(submissions)
        scored = [submission.score for submission in submissions if submission.score is not None]
        if scored:
            average_score = round(sum(scored) / len(scored), 1)

    return {
        "enrollment_id": enrollment.id,
        "classroom_id": classroom.id,
        "course_id": course.id,
        "course_name": course.name,
        "batch_name": classroom.batch_name,
        "progress_percent": enrollment.progress_percent,
        "status": enrollment.status,
        "attendance": {
            "total_sessions": total_sessions,
            "attended_sessions": attended_sessions,
            "percentage": round((attended_sessions / total_sessions) * 100, 1) if total_sessions else 0,
        },
        "assignments": {
            "total": len(assignments),
            "completed": completed_assignments,
            "percentage": round((completed_assignments / len(assignments)) * 100, 1) if assignments else 0,
        },
        "tests": {
            "total": len(tests),
            "submitted": submitted_tests,
            "percentage": round((submitted_tests / len(tests)) * 100, 1) if tests else 0,
            "average_score": average_score,
        },
    }


@router.get("/")
def list_enrollments(
    classroom_id: int | None = None,
    student_user_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_staff(current_user)

    query = db.query(Enrollment, User, Classroom, Course).join(
        User,
        User.id == Enrollment.user_id
    ).join(
        Classroom,
        Classroom.id == Enrollment.classroom_id
    ).join(
        Course,
        Course.id == Classroom.course_id
    )

    if classroom_id is not None:
        query = query.filter(Enrollment.classroom_id == classroom_id)
    if student_user_id is not None:
        query = query.filter(Enrollment.user_id == student_user_id)
    if current_user.get("role") == "instructor":
        query = query.join(
            InstructorEnrollment,
            InstructorEnrollment.classroom_id == Classroom.id
        ).filter(
            InstructorEnrollment.user_id == current_user.get("user_id")
        )

    return [
        _enrollment_payload(enrollment, student, classroom, course)
        for enrollment, student, classroom, course in query.all()
    ]


@router.get("/{enrollment_id}")
def get_enrollment(
    enrollment_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    enrollment, student, classroom, course = _get_enrollment_row(db, enrollment_id)

    if current_user.get("role") == "student" and current_user.get("user_id") != enrollment.user_id:
        raise HTTPException(status_code=403, detail="Cannot view another student's enrollment")
    if current_user.get("role") == "instructor" and not _can_access_classroom(db, current_user, classroom.id):
        raise HTTPException(status_code=403, detail="Instructor is not assigned to this classroom")

    return _enrollment_payload(enrollment, student, classroom, course)


@router.put("/{enrollment_id}")
def update_enrollment(
    enrollment_id: int,
    payload: EnrollmentUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_staff(current_user)
    enrollment, student, classroom, course = _get_enrollment_row(db, enrollment_id)
    if not _can_access_classroom(db, current_user, classroom.id):
        raise HTTPException(status_code=403, detail="Not assigned to this classroom")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(enrollment, field, value)

    db.commit()
    db.refresh(enrollment)

    return _enrollment_payload(enrollment, student, classroom, course)


@router.delete("/{enrollment_id}")
def delete_enrollment(
    enrollment_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_staff(current_user)
    enrollment, _, classroom, _ = _get_enrollment_row(db, enrollment_id)
    if not _can_access_classroom(db, current_user, classroom.id):
        raise HTTPException(status_code=403, detail="Not assigned to this classroom")

    db.delete(enrollment)
    db.commit()

    return {"message": "Enrollment deleted successfully", "enrollment_id": enrollment_id}


@router.post("/{enrollment_id}/transfer")
def transfer_student(
    enrollment_id: int,
    payload: TransferStudentRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_staff(current_user)
    enrollment, student, source_classroom, _ = _get_enrollment_row(db, enrollment_id)

    target_classroom = db.query(Classroom).filter(
        Classroom.id == payload.classroom_id
    ).first()
    if not target_classroom:
        raise HTTPException(status_code=404, detail="Target classroom not found")
    if target_classroom.id == source_classroom.id:
        raise HTTPException(status_code=400, detail="Student is already in this classroom")
    if not _can_access_classroom(db, current_user, source_classroom.id):
        raise HTTPException(status_code=403, detail="Not assigned to the source classroom")
    if not _can_access_classroom(db, current_user, target_classroom.id):
        raise HTTPException(status_code=403, detail="Not assigned to the target classroom")

    duplicate = db.query(Enrollment).filter(
        Enrollment.user_id == enrollment.user_id,
        Enrollment.classroom_id == target_classroom.id
    ).first()
    if duplicate:
        raise HTTPException(status_code=400, detail="Student is already enrolled in target classroom")

    enrollment.classroom_id = target_classroom.id
    db.commit()

    _, _, classroom, course = _get_enrollment_row(db, enrollment_id)
    return {
        "message": "Student transferred successfully",
        **_enrollment_payload(enrollment, student, classroom, course),
    }


@router.get("/{enrollment_id}/progress")
def get_enrollment_progress(
    enrollment_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    enrollment, student, classroom, course = _get_enrollment_row(db, enrollment_id)

    if current_user.get("role") == "student" and current_user.get("user_id") != enrollment.user_id:
        raise HTTPException(status_code=403, detail="Cannot view another student's progress")
    if current_user.get("role") == "instructor" and not _can_access_classroom(db, current_user, classroom.id):
        raise HTTPException(status_code=403, detail="Instructor is not assigned to this classroom")

    return {
        "student": {
            "user_id": student.id,
            "student_id": student.student_id,
            "name": student.name,
            "email": student.email,
        },
        **_progress_for_enrollment(db, enrollment, classroom, course),
    }
