from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.auth import LoginRequest, TokenResponse, RegisterAdminRequest, ChangePasswordRequest
from app.services.auth_service import login_user, register_admin, change_password
from app.middleware.auth_middleware import get_current_user
from app.models.user import User

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    return login_user(data.email, data.password, db)


@router.post("/register-admin")
def register_admin_endpoint(data: RegisterAdminRequest, db: Session = Depends(get_db)):
    user = register_admin(data.email, data.password, data.admin_secret, db)
    return {"message": "Admin registered successfully", "user_id": str(user.id)}


@router.post("/change-password")
def change_password_endpoint(
    data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    change_password(current_user, data.current_password, data.new_password, db)
    return {"message": "Password changed successfully"}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "role": current_user.role,
        "is_active": current_user.is_active,
    }
