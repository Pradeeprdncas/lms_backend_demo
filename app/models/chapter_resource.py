from sqlalchemy import Column,Integer,String,ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base

class ChapterResource(Base):

    __tablename__ = "chapter_resources"

    id = Column(Integer, primary_key=True)

    chapter_id = Column(
        Integer,
        ForeignKey("chapters.id"),
        nullable=False
    )

    file_name = Column(String)

    file_url = Column(String)

    chapter = relationship(
        "Chapter",
        back_populates="resources"
    )