import os
import re
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from config import UPLOAD_FOLDER, BASE_DIR
from jwt_auth import get_current_user
from db import save_evaluation_result, get_user_evaluations
from evaluator import extract_text_from_file_or_content, evaluate_answers

router = APIRouter(prefix="/api/evaluation", tags=["Evaluation"])


def sanitize_filename(filename: str) -> str:
    cleaned = re.sub(r'[^a-zA-Z0-9_.-]', '_', filename)
    return cleaned or "document.txt"


@router.post("/evaluate")
async def evaluate_sheet(
    ref_file: Optional[UploadFile] = File(None),
    ref_text: Optional[str] = Form(""),
    student_file: Optional[UploadFile] = File(None),
    student_text: Optional[str] = Form(""),
    current_user: dict = Depends(get_current_user)
):
    reference_answer = ""
    ref_filename = "Pasted Reference Answer"

    if ref_file and ref_file.filename:
        ref_filename = sanitize_filename(ref_file.filename)
        ref_path = os.path.join(UPLOAD_FOLDER, ref_filename)
        content = await ref_file.read()
        with open(ref_path, "wb") as f:
            f.write(content)
        reference_answer = extract_text_from_file_or_content(file_path=ref_path)
    elif ref_text and ref_text.strip():
        reference_answer = ref_text.strip()
    else:
        default_ref = os.path.join(BASE_DIR, "reference_answers.txt")
        if not os.path.exists(default_ref):
            default_ref = os.path.join(os.path.dirname(BASE_DIR), "reference_answers.txt")
        if os.path.exists(default_ref):
            reference_answer = extract_text_from_file_or_content(file_path=default_ref)
            ref_filename = "reference_answers.txt (Default)"

    student_answer = ""
    student_filename = "Pasted Student Response"

    if student_file and student_file.filename:
        student_filename = sanitize_filename(student_file.filename)
        stu_path = os.path.join(UPLOAD_FOLDER, student_filename)
        content = await student_file.read()
        with open(stu_path, "wb") as f:
            f.write(content)
        student_answer = extract_text_from_file_or_content(file_path=stu_path)
    elif student_text and student_text.strip():
        student_answer = student_text.strip()

    if not reference_answer:
        raise HTTPException(status_code=400, detail="Please upload or paste the Correct Reference Answer Sheet.")
    if not student_answer:
        raise HTTPException(status_code=400, detail="Please upload or paste the Student Answer Sheet.")

    try:
        eval_result = evaluate_answers(reference_answer, student_answer)
        user_id = current_user.get('user_id')

        try:
            save_evaluation_result(
                user_id=user_id,
                ref_filename=ref_filename,
                student_filename=student_filename,
                score=eval_result['score'],
                similarity_pct=eval_result['similarity_pct'],
                keyword_coverage_pct=eval_result['coverage_pct'],
                completeness_score=eval_result['completeness_score'],
                feedback=eval_result['feedback_summary']
            )
        except Exception:
            pass

        return {
            "success": True,
            "student_answer": student_answer,
            "reference_answer": reference_answer,
            "score": eval_result['score'],
            "score_100": eval_result['score_100'],
            "grade": eval_result['grade'],
            "similarity_pct": eval_result['similarity_pct'],
            "coverage_pct": eval_result['coverage_pct'],
            "completeness_score": eval_result['completeness_score'],
            "matched_concepts": eval_result['matched_concepts'],
            "missing_concepts": eval_result['missing_concepts'],
            "feedback_summary": eval_result['feedback_summary'],
            "recommendations": eval_result['recommendations'],
            "ref_word_count": eval_result['ref_word_count'],
            "student_word_count": eval_result['student_word_count']
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Evaluation failed: {str(e)}")


@router.get("/history")
async def get_history(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get('user_id')
    history = []
    try:
        history = get_user_evaluations(user_id=user_id, limit=20) or []
    except Exception:
        history = []
    return {"history": history}
