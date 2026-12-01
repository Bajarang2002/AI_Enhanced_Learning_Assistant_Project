from fastapi import APIRouter, HTTPException, Depends
from jwt_auth import get_current_user
from schemas import QuestionGenRequest
from train_model_pipeline import ModelQAGenerator
from subjective import SubjectiveTest

router = APIRouter(prefix="/api/questions", tags=["Questions"])


@router.post("/generate")
async def generate_questions(
    req: QuestionGenRequest,
    current_user: dict = Depends(get_current_user)
):
    input_text = req.itext.strip()
    test_type = (req.test_type or "objective").lower()
    num_questions = int(req.noq or 5)

    if not input_text:
        raise HTTPException(status_code=400, detail="Please provide content to generate questions.")

    try:
        generator = ModelQAGenerator()
        qa_results = generator.generate_all(input_text, test_type=test_type, num_questions=num_questions)

        if not qa_results:
            subj = SubjectiveTest(input_text, num_questions)
            q_list, a_list = subj.generate_test()
            qa_results = list(zip(q_list, a_list))

        items = [{"question": q, "answer": a} for q, a in qa_results]
        return {
            "success": True,
            "test_type": test_type,
            "count": len(items),
            "questions": items
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating questions: {str(e)}")
