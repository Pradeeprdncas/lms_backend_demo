from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime

from app.database import Base

class Module(Base):
    __tablename__ = "modules"

    id = Column(Integer, primary_key=True)

    module_name = Column(String, nullable=False)

    order_index = Column(Integer, default=1)

    status = Column(String, default="Ongoing")

    course_id = Column(
        Integer,
        ForeignKey("courses.id"),
        nullable=False
    )

    batch_name = Column(String)

    chapters = relationship(
        "Chapter",
        back_populates="module",
        cascade="all, delete-orphan"
    )
class Chapter(Base):

    __tablename__ = "chapters"

    id = Column(Integer, primary_key=True)

    title = Column(String, nullable=False)

    order_index = Column(Integer, default=1)

    module_id = Column(
        Integer,
        ForeignKey("modules.id"),
        nullable=False
    )

    module = relationship(
        "Module",
        back_populates="chapters"
    )

    resources = relationship(
        "ChapterResource",
        back_populates="chapter",
        cascade="all, delete-orphan"
    )




    from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base





class ChapterResource(Base):
    __tablename__ = "chapter_resources"

    id = Column(Integer, primary_key=True)

    chapter_id = Column(
        Integer,
        ForeignKey("chapters.id")
    )

    file_name = Column(String)

    file_url = Column(String)

    chapter = relationship(
        "Chapter",
        back_populates="resources"
    )