from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/sams_db"
    # DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/sams_db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # JWT
    SECRET_KEY: str = "change-this-secret-key-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # Cloudinary
    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""

    # Razorpay
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""

    # SMTP Email
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = "amanprojectpublic@gmail.com"
    SMTP_PASSWORD: str = "actlfapqsyzexcze"
    MAIL_FROM: str = "amanprojectpublic@gmail.com"
    MAIL_FROM_NAME: str = "SAMS System"

    # App
    INSTITUTION_NAME: str = "Smart Academy"
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"
    ADMIN_SECRET: str = "SAMS_ADMIN_2024"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
