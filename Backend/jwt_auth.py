"""
=============================================================================
AI-Enhanced Learning Assistant - JWT (JSON Web Token) Authentication Engine
=============================================================================
Pure-Python, zero-dependency, RFC 7519 compliant JWT generator & validator.
Implements HMAC-SHA256 (HS256) signature verification, base64url encoding,
expiration enforcement, and FastAPI authentication dependencies.
=============================================================================
"""

import os
import json
import hmac
import hashlib
import base64
import time
from typing import Optional, Dict, Any, Tuple
from fastapi import Request, HTTPException, status, Header, Cookie, Depends
from config import JWT_SECRET_KEY, JWT_ALGORITHM, DEFAULT_EXPIRATION_SECONDS


def _base64url_encode(data: bytes) -> str:
    """Encodes bytes to base64url string without padding."""
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('utf-8')


def _base64url_decode(data_str: str) -> bytes:
    """Decodes base64url string with proper padding."""
    padding_needed = 4 - (len(data_str) % 4)
    if padding_needed and padding_needed != 4:
        data_str += '=' * padding_needed
    return base64.urlsafe_b64decode(data_str.encode('utf-8'))


def generate_jwt_token(
    user_id: int,
    username: str,
    email: Optional[str] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
    expires_in: int = DEFAULT_EXPIRATION_SECONDS
) -> str:
    """
    Generates a cryptographically signed JWT token (HS256).
    """
    now = int(time.time())
    header = {
        "alg": JWT_ALGORITHM,
        "typ": "JWT"
    }

    payload = {
        "sub": str(user_id),
        "user_id": user_id,
        "username": username,
        "email": email or "",
        "iat": now,
        "exp": now + expires_in
    }

    if extra_claims and isinstance(extra_claims, dict):
        payload.update(extra_claims)

    header_bytes = json.dumps(header, separators=(',', ':')).encode('utf-8')
    payload_bytes = json.dumps(payload, separators=(',', ':')).encode('utf-8')

    encoded_header = _base64url_encode(header_bytes)
    encoded_payload = _base64url_encode(payload_bytes)

    signing_input = f"{encoded_header}.{encoded_payload}".encode('utf-8')
    signature = hmac.new(JWT_SECRET_KEY.encode('utf-8'), signing_input, hashlib.sha256).digest()
    encoded_signature = _base64url_encode(signature)

    return f"{encoded_header}.{encoded_payload}.{encoded_signature}"


def decode_jwt_token(token: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Decodes and validates a JWT token.
    Returns (payload_dict, None) on success or (None, error_message) on failure.
    """
    if not token or not isinstance(token, str):
        return None, "Token missing or invalid format."

    parts = token.strip().split('.')
    if len(parts) != 3:
        return None, "Malformed JWT token structure."

    encoded_header, encoded_payload, encoded_signature = parts

    try:
        signing_input = f"{encoded_header}.{encoded_payload}".encode('utf-8')
        expected_sig = hmac.new(JWT_SECRET_KEY.encode('utf-8'), signing_input, hashlib.sha256).digest()
        actual_sig = _base64url_decode(encoded_signature)

        if not hmac.compare_digest(expected_sig, actual_sig):
            return None, "Invalid token cryptographic signature."

        payload_bytes = _base64url_decode(encoded_payload)
        payload = json.loads(payload_bytes.decode('utf-8'))

        # Check expiration
        now = int(time.time())
        if 'exp' in payload and now > payload['exp']:
            return None, "Token has expired."

        return payload, None

    except Exception as e:
        return None, f"Token decode exception: {str(e)}"


def get_token_from_request(
    request: Request,
    authorization: Optional[str] = Header(None),
    jwt_token: Optional[str] = Cookie(None)
) -> Optional[str]:
    """
    Retrieves JWT token from Authorization Header or Cookies.
    """
    if authorization and authorization.startswith('Bearer '):
        return authorization[7:].strip()
    if jwt_token:
        return jwt_token
    # Check headers directly in case authorization was formatted with different case
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    return None


async def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(None),
    jwt_token: Optional[str] = Cookie(None)
) -> Dict[str, Any]:
    """
    FastAPI dependency ensuring valid JWT authentication before executing endpoint.
    """
    token = get_token_from_request(request, authorization, jwt_token)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required: JWT token missing."
        )

    payload, error = decode_jwt_token(token)
    if error or not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Unauthorized: {error or 'Invalid token'}"
        )

    return payload


async def get_optional_user(
    request: Request,
    authorization: Optional[str] = Header(None),
    jwt_token: Optional[str] = Cookie(None)
) -> Optional[Dict[str, Any]]:
    """
    FastAPI dependency that returns user payload if token is valid, or None if not provided.
    """
    token = get_token_from_request(request, authorization, jwt_token)
    if not token:
        return None
    payload, error = decode_jwt_token(token)
    if error or not payload:
        return None
    return payload
