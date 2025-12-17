"""
Authentication Middleware for FastAPI
"""
from fastapi import Request, HTTPException, status
from typing import Optional, Dict, Any
from ...infrastructure.auth_service import auth_service
from ...shared.auth_config import AuthConfig
from ...shared.exceptions import AuthenticationError
from ...shared.logger import logger


async def authenticate_request(request: Request) -> Dict[str, Any]:
    """
    Authenticate request and return user context
    
    Supports multiple auth methods:
    1. JWT Bearer Token (Authorization: Bearer <token>)
    2. API Key (X-API-Key: <key>)
    3. OAuth Token (Authorization: Bearer <token>)
    
    Returns:
        User context dict with user_id, email, role, auth_method
        
    Raises:
        HTTPException: If authentication fails
    """
    # Try JWT Bearer Token first
    authorization = request.headers.get("Authorization")
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "").strip()
        
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token is required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        try:
            # Try JWT validation
            if AuthConfig.ENABLE_JWT_AUTH:
                payload = auth_service.validate_jwt_token(token)
                return payload.to_user_context()
        except AuthenticationError as e:
            # If JWT fails, might be OAuth token (not implemented yet)
            logger.warning(f"JWT validation failed: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=str(e),
                headers={"WWW-Authenticate": "Bearer"},
            )
    
    # Try API Key
    api_key = request.headers.get(AuthConfig.API_KEY_HEADER)
    if api_key:
        try:
            if AuthConfig.ENABLE_API_KEY_AUTH:
                context = auth_service.validate_api_key(api_key)
                return context.to_dict()
        except AuthenticationError as e:
            logger.warning(f"API key validation failed: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=str(e),
            )
    
    # No authentication provided
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required. Provide JWT token (Authorization: Bearer <token>) or API key (X-API-Key: <key>)",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_optional_auth(request: Request) -> Optional[Dict[str, Any]]:
    """
    Get user context if authenticated, return None if not
    
    Use for endpoints that work with or without auth
    
    Returns:
        User context dict if authenticated, None otherwise
    """
    try:
        return await authenticate_request(request)
    except HTTPException:
        return None


def require_role(allowed_roles: list[str]):
    """
    Dependency factory to require specific roles
    
    Usage:
        @app.get("/admin")
        async def admin_endpoint(user: dict = Depends(require_role(["admin"]))):
            ...
    """
    async def role_checker(request: Request) -> Dict[str, Any]:
        user_context = await authenticate_request(request)
        
        user_role = user_context.get("role")
        if user_role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {allowed_roles}",
            )
        
        return user_context
    
    return role_checker

