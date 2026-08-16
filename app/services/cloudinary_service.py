import base64
from typing import Optional
import cloudinary
import cloudinary.uploader
from app.config import settings

cloudinary.config(
    cloud_name=settings.CLOUDINARY_CLOUD_NAME,
    api_key=settings.CLOUDINARY_API_KEY,
    api_secret=settings.CLOUDINARY_API_SECRET,
)


def upload_base64_image(image_base64: str, folder: str = "sams/students") -> Optional[str]:
    """Upload a base64 image to Cloudinary and return the secure URL."""
    try:
        if "," in image_base64:
            image_base64 = image_base64.split(",", 1)[1]

        result = cloudinary.uploader.upload(
            f"data:image/jpeg;base64,{image_base64}",
            folder=folder,
            resource_type="image",
            quality="auto",
            fetch_format="auto",
        )
        return result.get("secure_url")
    except Exception as e:
        print(f"Cloudinary upload error: {e}")
        return None


def upload_file_bytes(file_bytes: bytes, filename: str, folder: str = "sams/documents") -> Optional[str]:
    """Upload raw bytes (e.g. a PDF) to Cloudinary."""
    try:
        result = cloudinary.uploader.upload(
            file_bytes,
            folder=folder,
            public_id=filename,
            resource_type="auto",
        )
        return result.get("secure_url")
    except Exception as e:
        print(f"Cloudinary upload error: {e}")
        return None


def delete_image_by_url(url: str) -> bool:
    """Delete a Cloudinary image by its URL."""
    try:
        # Extract public_id from URL
        parts = url.split("/")
        upload_idx = parts.index("upload") if "upload" in parts else -1
        if upload_idx == -1:
            return False
        public_id_parts = parts[upload_idx + 2:]  # skip version
        public_id = "/".join(public_id_parts).rsplit(".", 1)[0]
        cloudinary.uploader.destroy(public_id)
        return True
    except Exception as e:
        print(f"Cloudinary delete error: {e}")
        return False
