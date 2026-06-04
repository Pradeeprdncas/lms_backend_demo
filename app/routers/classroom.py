from fastapi import APIRouter, Depends, HTTPException, Body
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.classroom import Classroom
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.instructor_enrollment import InstructorEnrollment
from app.models.session import ClassSession
from app.models.user import User

# IMPORTANT
from app.utils.security import get_current_user

from app.schemas import ClassroomResponse



router = APIRouter(
    prefix="/classrooms",
    tags=["Classrooms"]
)


class ClassroomUpdate(BaseModel):
    course_id: int | None = None
    batch_name: str | None = None
    room_name: str | None = None
    instructor_id: int | None = None
    schedule_type: str | None = None
    start_month: str | None = None


def generate_batch_code(course_name: str, batch_name: str):
    course_part = "".join(
        word[0].upper()
        for word in course_name.split()
        if word
    )

    batch_part = batch_name.upper().replace(" ", "-")

    return f"{course_part}-{batch_part}"


@router.post("/")
def create_classroom(
    course_id: int = Body(...),
    batch_name: str = Body(...),
    room_name: str = Body(...),
    schedule_type: str = Body(None),
    start_month: str = Body(None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Only admins can create classrooms"
        )

    course = db.query(Course).filter(
        Course.id == course_id
    ).first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="Course not found"
        )

    existing = db.query(Classroom).filter(
        Classroom.course_id == course_id,
        Classroom.batch_name == batch_name
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Batch already exists"
        )

    batch_code = generate_batch_code(
        course.name,
        batch_name
    )

    classroom = Classroom(
        course_id=course_id,
        batch_name=batch_name,
        room_name=room_name,
        instructor_id=None,
        instructor_name=None,
        batch_code=batch_code,
        schedule_type=schedule_type,
        start_month=start_month
    )

    db.add(classroom)

    db.commit()

    db.refresh(classroom)

    return classroom


    
# -------------------------------------------------------------------
# LIST CLASSROOMS
# -------------------------------------------------------------------
@router.get(
    "/",
    response_model=list[ClassroomResponse]
)
def list_classrooms(
    current_user: dict = Depends(get_current_user),

    db: Session = Depends(get_db),
):

    classrooms = db.query(Classroom).all()

    return classrooms


@router.get("/{classroom_id}", response_model=ClassroomResponse)
def get_classroom(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    classroom = db.query(Classroom).filter(Classroom.id == classroom_id).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    return classroom


@router.put("/{classroom_id}", response_model=ClassroomResponse)
def update_classroom(
    classroom_id: int,
    payload: ClassroomUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can update classrooms")

    classroom = db.query(Classroom).filter(Classroom.id == classroom_id).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    update_data = payload.model_dump(exclude_unset=True)

    if "course_id" in update_data and update_data["course_id"] is not None:
        course = db.query(Course).filter(Course.id == update_data["course_id"]).first()
        if not course:
            raise HTTPException(status_code=404, detail="Course not found")

    if "instructor_id" in update_data:
        instructor_id = update_data["instructor_id"]
        if instructor_id is None:
            classroom.instructor_id = None
            classroom.instructor_name = None
            db.query(InstructorEnrollment).filter(
                InstructorEnrollment.classroom_id == classroom.id
            ).delete(synchronize_session=False)
        else:
            instructor = db.query(User).filter(
                User.id == instructor_id,
                User.role == "instructor"
            ).first()
            if not instructor:
                raise HTTPException(status_code=404, detail="Instructor not found")

            classroom.instructor_id = instructor.id
            classroom.instructor_name = instructor.name

            assignment = db.query(InstructorEnrollment).filter(
                InstructorEnrollment.user_id == instructor.id,
                InstructorEnrollment.classroom_id == classroom.id
            ).first()
            if not assignment:
                db.add(InstructorEnrollment(
                    user_id=instructor.id,
                    classroom_id=classroom.id
                ))

    for field in ("course_id", "batch_name", "room_name", "schedule_type", "start_month"):
        if field in update_data:
            setattr(classroom, field, update_data[field])

    if "course_id" in update_data or "batch_name" in update_data:
        course = db.query(Course).filter(Course.id == classroom.course_id).first()
        if course:
            classroom.batch_code = generate_batch_code(course.name, classroom.batch_name)

    db.commit()
    db.refresh(classroom)

    return classroom


@router.delete("/{classroom_id}")
def delete_classroom(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can delete classrooms")

    classroom = db.query(Classroom).filter(Classroom.id == classroom_id).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    session_count = db.query(ClassSession).filter(
        ClassSession.classroom_id == classroom_id
    ).count()
    if session_count:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete a classroom with class sessions"
        )

    db.query(Enrollment).filter(
        Enrollment.classroom_id == classroom_id
    ).delete(synchronize_session=False)
    db.query(InstructorEnrollment).filter(
        InstructorEnrollment.classroom_id == classroom_id
    ).delete(synchronize_session=False)
    db.delete(classroom)
    db.commit()

    return {"message": "Classroom deleted successfully", "classroom_id": classroom_id}


@router.get("/{classroom_id}/students")
def list_classroom_students(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    classroom = db.query(Classroom).filter(Classroom.id == classroom_id).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    rows = db.query(Enrollment, User).join(
        User,
        User.id == Enrollment.user_id
    ).filter(
        Enrollment.classroom_id == classroom_id,
        User.role == "student"
    ).all()

    return [
        {
            "enrollment_id": enrollment.id,
            "user_id": student.id,
            "student_id": student.student_id,
            "name": student.name,
            "email": student.email,
            "progress_percent": enrollment.progress_percent,
            "status": enrollment.status,
        }
        for enrollment, student in rows
    ]


@router.get("/{classroom_id}/instructors")
def list_classroom_instructors(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    classroom = db.query(Classroom).filter(Classroom.id == classroom_id).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    rows = db.query(InstructorEnrollment, User).join(
        User,
        User.id == InstructorEnrollment.user_id
    ).filter(
        InstructorEnrollment.classroom_id == classroom_id,
        User.role == "instructor"
    ).all()

    instructors = [
        {
            "assignment_id": assignment.id,
            "user_id": instructor.id,
            "instructor_id": instructor.student_id,
            "name": instructor.name,
            "email": instructor.email,
        }
        for assignment, instructor in rows
    ]

    if classroom.instructor_id and all(
        item["user_id"] != classroom.instructor_id
        for item in instructors
    ):
        instructor = db.query(User).filter(User.id == classroom.instructor_id).first()
        if instructor:
            instructors.append({
                "assignment_id": None,
                "user_id": instructor.id,
                "instructor_id": instructor.student_id,
                "name": instructor.name,
                "email": instructor.email,
            })

    return instructors
