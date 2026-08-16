from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

from app.config import settings
from app.database import engine, Base
from app.routers import auth, student, admin, attendance, ai_attendance, courses, leaves, notifications, payments

# Create tables (Alembic handles migrations in production)
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Smart Attendance Management System",
    description="AI-powered attendance tracking with face recognition and dress code detection",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files for face data
os.makedirs("face_data", exist_ok=True)

# Routers
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(student.router, prefix="/students", tags=["Students"])
app.include_router(admin.router, prefix="/admin", tags=["Admin"])
app.include_router(attendance.router, prefix="/attendance", tags=["Attendance"])
app.include_router(ai_attendance.router, prefix="/ai-attendance", tags=["AI Attendance"])
app.include_router(courses.router, prefix="/courses", tags=["Courses"])
app.include_router(leaves.router, prefix="/leaves", tags=["Leaves"])
app.include_router(notifications.router, prefix="/notifications", tags=["Notifications"])
app.include_router(payments.router, prefix="/payments", tags=["Payments"])


@app.get("/", tags=["Health"])
async def root():
    return {"message": "SAMS API is running", "version": "1.0.0"}


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy", "institution": settings.INSTITUTION_NAME}
