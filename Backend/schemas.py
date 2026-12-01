from typing import Optional, List, Dict, Any
from pydantic import BaseModel, EmailStr, Field

class UserSignupRequest(BaseModel):
    first_name: str
    last_name: str
    username: str
    email: EmailStr
    password: str

class UserLoginRequest(BaseModel):
    username: str
    password: str
    remember: Optional[bool] = True

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

class UserResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    username: str
    email: str
    profile_image: str

class AuthResponse(BaseModel):
    success: bool
    message: str
    token: Optional[str] = None
    user: Optional[UserResponse] = None

class QuestionGenRequest(BaseModel):
    itext: str
    test_type: Optional[str] = "objective"  # objective, subjective, comprehensive
    noq: Optional[int] = 5

class QuestionAnswerItem(BaseModel):
    question: str
    answer: str

class EvaluationResultResponse(BaseModel):
    score: float
    score_100: float
    grade: str
    similarity_pct: float
    coverage_pct: float
    completeness_score: float
    matched_concepts: List[str]
    missing_concepts: List[str]
    feedback_summary: str
    recommendations: List[str]
    ref_word_count: int
    student_word_count: int
    reference_answer: str
    student_answer: str

class GenericResponse(BaseModel):
    success: bool
    message: str
    data: Optional[Any] = None
