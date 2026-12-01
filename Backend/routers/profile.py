import os
import time
import re
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from config import PROFILE_FOLDER
from db import get_user_by_id, update_user_profile, delete_user_profile_image
from jwt_auth import get_current_user
from schemas import UserResponse, GenericResponse

router = APIRouter(prefix="/api/profile", tags=["Profile"])


def sanitize_filename(filename: str) -> str:
    cleaned = re.sub(r'[^a-zA-Z0-9_.-]', '_', filename)
    return cleaned or "avatar.jpg"


@router.get("", response_model=UserResponse)
async def get_profile(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get('user_id')
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse(
        id=user['id'],
        first_name=user.get('first_name', ''),
        last_name=user.get('last_name', ''),
        username=user['username'],
        email=user.get('email', ''),
        profile_image=user.get('profile_image') or 'profile_images/default.png'
    )


@router.post("", response_model=UserResponse)
async def update_profile_endpoint(
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: str = Form(...),
    profile_image: Optional[UploadFile] = File(None),
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user.get('user_id')
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    image_url = user.get('profile_image') or 'profile_images/default.png'

    if profile_image and profile_image.filename:
        ext = os.path.splitext(profile_image.filename)[1].lower()
        if not ext:
            ext = '.jpg'
        safe_base = sanitize_filename(os.path.splitext(profile_image.filename)[0])
        filename = f"user_{user_id}_{int(time.time())}_{safe_base}{ext}"
        image_path = os.path.join(PROFILE_FOLDER, filename)

        contents = await profile_image.read()
        with open(image_path, "wb") as f:
            f.write(contents)

        image_url = f"profile_images/{filename}"

    update_user_profile(user_id, first_name.strip(), last_name.strip(), email.strip(), image_url)
    updated = get_user_by_id(user_id)

    return UserResponse(
        id=updated['id'],
        first_name=updated.get('first_name', ''),
        last_name=updated.get('last_name', ''),
        username=updated['username'],
        email=updated.get('email', ''),
        profile_image=updated.get('profile_image', image_url)
    )


@router.post("/delete-image", response_model=GenericResponse)
async def delete_image(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get('user_id')
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    current_img = user.get('profile_image', '')
    if current_img and 'default' not in current_img:
        rel_file = current_img.replace('profile_images/', '')
        file_disk = os.path.join(PROFILE_FOLDER, rel_file)
        if os.path.exists(file_disk):
            try:
                os.remove(file_disk)
            except Exception:
                pass

    delete_user_profile_image(user_id)
    return GenericResponse(
        success=True,
        message="Profile photo removed successfully.",
        data={"profile_image": "profile_images/default.png"}
    )
