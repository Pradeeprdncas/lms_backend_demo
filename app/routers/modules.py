from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.database import SessionLocal
from app.utils.security import get_current_user
from app.models.module import Module, Chapter
from app.models.user import User
from app.schemas import (
    ModuleCreate, ModuleResponse,
    ChapterCreate, ChapterResponse
)
from sqlalchemy.orm import joinedload

from sqlalchemy import (
    Column,
    Integer,
    String,
    ForeignKey,
    DateTime
)

from sqlalchemy.orm import relationship
from datetime import datetime

from app.database import Base
router = APIRouter(prefix="/modules", tags=["Modules"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def check_instructor(current_user: dict):
    if current_user.get("role") != "instructor":
        raise HTTPException(status_code=403, detail="Not authorized. Instructor only.")

# --- INSTRUCTOR APIs ---

@router.post("/", response_model=ModuleResponse)
def create_module(
    module: ModuleCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    check_instructor(current_user)
    
    new_module = Module(
        title=module.title,
        order_index=module.order_index,
        course_id=module.course_id,
        batch_name=module.batch_name
    )
    db.add(new_module)
    db.commit()
    db.refresh(new_module)
    return new_module

@router.post("/{module_id}/chapters", response_model=ChapterResponse)
def add_chapter(
    module_id: int,
    chapter: ChapterCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    check_instructor(current_user)
    
    db_module = db.query(Module).filter(Module.id == module_id).first()
    if not db_module:
        raise HTTPException(status_code=404, detail="Module not found")
        
    new_chapter = Chapter(
        title=chapter.title,
        order_index=chapter.order_index,
        module_id=module_id
    )
    db.add(new_chapter)
    db.commit()
    db.refresh(new_chapter)
    return new_chapter


# --- READ APIs (Instructor and Student) ---


@router.get("/")
def get_modules(
    course_id: int,
    batch_name: str | None = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    query = (
        db.query(Module)
        .options(
            joinedload(Module.chapters)
            .joinedload(Chapter.resources)
        )
        .filter(
            Module.course_id == course_id
        )
    )

    if batch_name:
        query = query.filter(
            Module.batch_name == batch_name
        )

    modules = (
        query.order_by(
            Module.order_index
        )
        .all()
    )

    return modules

@router.post("/chapters/{chapter_id}/resources")
def upload_resource(
    chapter_id: int,
    file_name: str,
    file_url: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    check_instructor(current_user)

    chapter = db.query(Chapter).filter(
        Chapter.id == chapter_id
    ).first()

    if not chapter:
        raise HTTPException(
            status_code=404,
            detail="Chapter not found"
        )

    resource = ChapterResource(
        chapter_id=chapter_id,
        file_name=file_name,
        file_url=file_url
    )

    db.add(resource)

    db.commit()

    db.refresh(resource)

    return resource


@router.delete("/{module_id}")
def delete_module(
    module_id:int,
    db:Session=Depends(get_db),
    current_user:dict=Depends(get_current_user)
):

    check_instructor(current_user)

    module = db.query(Module).filter(
        Module.id == module_id
    ).first()

    if not module:
        raise HTTPException(
            status_code=404,
            detail="Module not found"
        )

    db.delete(module)

    db.commit()

    return {
        "message":"Module deleted"
    }