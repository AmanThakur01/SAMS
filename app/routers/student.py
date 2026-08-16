from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from uuid import UUID

from app.database import get_db
from app.middleware.auth_middleware import get_current_user, require_admin
from app.models.user import User
from app.schemas.student import StudentCreate, StudentUpdate, StudentOut, StudentListOut
from app.services.student_service import (
    create_student, update_student, get_all_students,
    get_student_by_id, delete_student, get_student_by_user_id,
)

router = APIRouter()


@router.post("/register", response_model=StudentOut)
def register_student(
    data: StudentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return create_student(data, db)


@router.get("/", response_model=List[StudentListOut])
def list_students(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return get_all_students(db, skip, limit)


@router.get("/me", response_model=StudentOut)
def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = get_student_by_user_id(current_user.id, db)
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return student


@router.get("/{student_id}", response_model=StudentOut)
def get_student(
    student_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    student = get_student_by_id(student_id, db)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    return student


@router.put("/{student_id}", response_model=StudentOut)
def update_student_endpoint(
    student_id: UUID,
    data: StudentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Admins can update any student; students can only update themselves
    if current_user.role.value == "student":
        student = get_student_by_user_id(current_user.id, db)
        if not student or student.id != student_id:
            raise HTTPException(status_code=403, detail="Cannot update another student's profile")
    return update_student(student_id, data, db)


@router.delete("/{student_id}")
def delete_student_endpoint(
    student_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    delete_student(student_id, db)
    return {"message": "Student deleted successfully"}
