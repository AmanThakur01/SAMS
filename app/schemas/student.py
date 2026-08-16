from pydantic import BaseModel, EmailStr
from typing import Optional, List
from uuid import UUID
from datetime import date, datetime
from app.models.student import GenderEnum


class ParentCreate(BaseModel):
    father_name: Optional[str] = None
    mother_name: Optional[str] = None
    father_mobile: Optional[str] = None
    mother_mobile: Optional[str] = None
    father_email: Optional[EmailStr] = None
    mother_email: Optional[EmailStr] = None


class ParentOut(ParentCreate):
    id: UUID
    student_id: UUID

    class Config:
        from_attributes = True


class StudentCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    date_of_birth: Optional[date] = None
    gender: Optional[GenderEnum] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    dress_color_lower_hsv: Optional[str] = None
    dress_color_upper_hsv: Optional[str] = None
    dress_color_name: Optional[str] = None
    course_ids: Optional[List[UUID]] = []
    parent: Optional[ParentCreate] = None
    photo_base64: Optional[str] = None  # base64 encoded photo


class StudentUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    dress_color_lower_hsv: Optional[str] = None
    dress_color_upper_hsv: Optional[str] = None
    dress_color_name: Optional[str] = None
    photo_base64: Optional[str] = None


class StudentOut(BaseModel):
    id: UUID
    user_id: UUID
    roll_number: str
    full_name: str
    date_of_birth: Optional[date]
    gender: Optional[GenderEnum]
    phone: Optional[str]
    address: Optional[str]
    photo_url: Optional[str]
    dress_color_lower_hsv: Optional[str]
    dress_color_upper_hsv: Optional[str]
    dress_color_name: Optional[str]
    created_at: datetime
    parent: Optional[ParentOut]

    class Config:
        from_attributes = True


class StudentListOut(BaseModel):
    id: UUID
    roll_number: str
    full_name: str
    phone: Optional[str]
    photo_url: Optional[str]
    dress_color_name: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
