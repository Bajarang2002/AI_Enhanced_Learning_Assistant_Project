import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
from fastapi import APIRouter, HTTPException, status, Response, Request, Depends
from itsdangerous import URLSafeTimedSerializer

from config import (
    SECRET_KEY, MAIL_SERVER, MAIL_PORT, MAIL_USE_TLS, MAIL_USERNAME, MAIL_PASSWORD, MAIL_DEFAULT_SENDER,
    DEFAULT_EXPIRATION_SECONDS
)
from db import (
    get_user_by_username,
    get_user_by_email,
    get_user_by_id,
    create_user,
    verify_user,
    update_user_password,
    update_user_password_by_id
)
from jwt_auth import (
    generate_jwt_token,
    get_current_user
)
from schemas import (
    UserSignupRequest,
    UserLoginRequest,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    AuthResponse,
    UserResponse,
    GenericResponse
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
serializer = URLSafeTimedSerializer(SECRET_KEY)


def send_reset_email(to_email: str, first_name: str, reset_url: str):
    """Sends password reset email via SMTP to the particular user email address."""
    if not MAIL_USERNAME or not MAIL_PASSWORD:
        return False, "SMTP email credentials are not configured in .env."

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = "Password Reset Request - AI-Enhanced Learning Assistant"
        from_sender = MAIL_DEFAULT_SENDER or MAIL_USERNAME
        msg["From"] = f"AI Learning Assistant <{from_sender}>"
        msg["To"] = to_email

        text_content = f"""Hello {first_name or 'User'},

We received a request to reset your password for your AI-Enhanced Learning Assistant account.
To set a new password, click the link below (valid for 1 hour):

{reset_url}

If you did not request this password reset, please disregard this email.
"""

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
          <meta charset="utf-8">
          <style>
            body {{ font-family: 'Segoe UI', Arial, sans-serif; background-color: #f8fafc; margin: 0; padding: 20px; color: #1e293b; }}
            .card {{ max-width: 560px; margin: 0 auto; background: #ffffff; border-radius: 12px; border: 1px solid #e2e8f0; overflow: hidden; box-shadow: 0 4px 18px rgba(0,0,0,0.06); }}
            .header {{ background: #800000; color: #ffffff; padding: 24px; text-align: center; }}
            .header h2 {{ margin: 0; font-size: 20px; font-weight: 700; }}
            .body {{ padding: 28px 24px; font-size: 15px; line-height: 1.6; }}
            .btn-wrap {{ text-align: center; margin: 24px 0; }}
            .btn {{ display: inline-block; background: #800000; color: #ffffff !important; padding: 12px 28px; border-radius: 8px; text-decoration: none; font-weight: 700; font-size: 15px; }}
            .link-text {{ font-size: 13px; color: #64748b; word-break: break-all; }}
            .footer {{ background: #f1f5f9; padding: 14px 24px; font-size: 12px; color: #64748b; text-align: center; border-top: 1px solid #e2e8f0; }}
          </style>
        </head>
        <body>
          <div class="card">
            <div class="header">
              <h2>AI-Enhanced Learning Assistant</h2>
            </div>
            <div class="body">
              <p>Hello <strong>{first_name or 'User'}</strong>,</p>
              <p>We received a request to reset your password. Click the button below to set a new password:</p>
              <div class="btn-wrap">
                <a href="{reset_url}" class="btn" target="_blank">Reset Password</a>
              </div>
              <p class="link-text">
                Or copy and paste this link into your browser:<br>
                <a href="{reset_url}" style="color: #800000;">{reset_url}</a>
              </p>
              <p style="font-size: 13px; color: #64748b; margin-top: 20px;">
                This link will expire in 1 hour. If you did not request this, you can safely ignore this email.
              </p>
            </div>
            <div class="footer">
              &copy; 2026 AI-Enhanced Learning Assistant. All rights reserved.
            </div>
          </div>
        </body>
        </html>
        """
        msg.attach(MIMEText(text_content, "plain"))
        msg.attach(MIMEText(html_content, "html"))

        if MAIL_PORT == 465:
            server = smtplib.SMTP_SSL(MAIL_SERVER, MAIL_PORT, timeout=4)
        else:
            server = smtplib.SMTP(MAIL_SERVER, MAIL_PORT, timeout=4)
            if MAIL_USE_TLS:
                server.starttls()

        server.login(MAIL_USERNAME, MAIL_PASSWORD)
        server.sendmail(from_sender, [to_email], msg.as_string())
        server.quit()
        return True, f"Password reset link has been successfully sent to {to_email}."
    except Exception as e:
        return False, f"Email delivery error ({e})."


@router.post("/signup", response_model=AuthResponse)
async def signup(req: UserSignupRequest, response: Response):
    first_name = req.first_name.strip()
    last_name = req.last_name.strip()
    username = req.username.strip()
    email = req.email.strip()
    password = req.password.strip()

    if not username or not email or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="All fields are required."
        )

    if len(password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 6 characters long."
        )

    if get_user_by_username(username):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists! Please enter a different one."
        )

    if get_user_by_email(email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered! Please use another or login."
        )

    create_user(first_name, last_name, username, email, password)

    # Do NOT issue JWT token or cookie upon signup!
    # User will be redirected to the Login page to authenticate with their new credentials.
    return AuthResponse(
        success=True,
        message="User registered successfully! Please login with your username and password.",
        token=None,
        user=None
    )


@router.post("/login", response_model=AuthResponse)
async def login(req: UserLoginRequest, response: Response):
    username = req.username.strip()
    password = req.password.strip()

    user = verify_user(username, password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password!"
        )

    token = generate_jwt_token(user['id'], user['username'], user.get('email'))

    # Set HTTP-only Cookie
    response.set_cookie(
        key="jwt_token",
        value=token,
        max_age=DEFAULT_EXPIRATION_SECONDS,
        httponly=True,
        samesite="lax"
    )

    user_data = UserResponse(
        id=user['id'],
        first_name=user.get('first_name') or user['username'],
        last_name=user.get('last_name', ''),
        username=user['username'],
        email=user.get('email', ''),
        profile_image=user.get('profile_image') or 'profile_images/default.png'
    )

    return AuthResponse(
        success=True,
        message="Login successful!",
        token=token,
        user=user_data
    )


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("jwt_token")
    return {"success": True, "message": "Logged out successfully."}


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(current_user: dict = Depends(get_current_user)):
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


@router.post("/change-password", response_model=GenericResponse)
async def change_password(req: ChangePasswordRequest, current_user: dict = Depends(get_current_user)):
    curr_pwd = req.current_password.strip()
    new_pwd = req.new_password.strip()

    if not curr_pwd or not new_pwd:
        raise HTTPException(status_code=400, detail="Both current and new passwords are required.")

    username = current_user.get('username')
    user_id = current_user.get('user_id')

    user = verify_user(username, curr_pwd)
    if not user:
        raise HTTPException(status_code=400, detail="Current password is incorrect.")

    update_user_password_by_id(user_id, new_pwd)
    return GenericResponse(success=True, message="Password updated successfully!")


@router.post("/forgot-password")
async def forgot_password(req: ForgotPasswordRequest):
    email = req.email.strip()
    user = get_user_by_email(email)
    if not user:
        raise HTTPException(status_code=404, detail="Email address is not registered in our system.")

    token = serializer.dumps(email, salt='password-reset-salt')
    # Angular frontend reset link
    reset_url = f"http://localhost:4200/reset-password/{token}"

    sent, msg = send_reset_email(email, user.get('first_name', 'User'), reset_url)
    return {
        "success": True,
        "message": msg if sent else f"Password reset link generated. (Note: {msg})",
        "reset_url": reset_url if not sent else None,
        "token": token
    }


@router.post("/reset-password")
async def reset_password(req: ResetPasswordRequest):
    try:
        email = serializer.loads(req.token, salt='password-reset-salt', max_age=3600)
    except Exception:
        raise HTTPException(status_code=400, detail="The password reset link is invalid or has expired.")

    new_pwd = req.new_password.strip()
    if not new_pwd or len(new_pwd) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")

    update_user_password(email, new_pwd)
    return {"success": True, "message": "Password updated successfully! Please login with your new password."}
