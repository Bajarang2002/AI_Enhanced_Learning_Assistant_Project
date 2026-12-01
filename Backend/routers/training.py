import os
import re
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from config import UPLOAD_FOLDER
from jwt_auth import get_current_user
from train_model_pipeline import train_model

router = APIRouter(prefix="/api/training", tags=["Training"])


def sanitize_filename(filename: str) -> str:
    cleaned = re.sub(r'[^a-zA-Z0-9_.-]', '_', filename)
    return cleaned or "dataset.txt"


@router.post("")
async def start_training(
    file: UploadFile = File(...),
    model_type: str = Form("LSTM"),
    epochs: int = Form(5),
    batch_size: int = Form(64),
    current_user: dict = Depends(get_current_user)
):
    if not file or not file.filename:
        raise HTTPException(status_code=400, detail="Please select a valid dataset file to upload.")

    safe_name = sanitize_filename(file.filename)
    file_path = os.path.join(UPLOAD_FOLDER, safe_name)

    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    user_id = current_user.get('user_id')

    try:
        results = train_model(
            file_path=file_path,
            model_type=model_type.upper(),
            epochs=epochs,
            batch_size=batch_size,
            user_id=user_id
        )
        return {
            "success": True,
            "message": f"Model ({model_type.upper()}) trained successfully!",
            "results": results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error during model training: {str(e)}")
