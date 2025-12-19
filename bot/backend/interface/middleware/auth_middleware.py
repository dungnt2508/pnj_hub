"""
Authentication Middleware for FastAPI

Tuân thủ authen_rules.txt:
- Auth xảy ra trước business, middleware reject sớm
- Router không biết auth logic
- UserContext là immutable
- Không log token
- Audit mọi quyết định auth (không log token)
"""
from fastapi import Request, HTTPException, status
from typing import Optional, Dict, Any
from ...infrastructure.auth_service import auth_service
from ...shared.auth_config import AuthConfig
from ...shared.exceptions import AuthenticationError
from ...shared.logger import logger


async def authenticate_request(request: Request) -> Dict[str, Any]:
    """
    Authenticate request và return user context
    
    RULE: Auth xảy ra trước business, middleware reject sớm
    RULE: Router không biết auth logic
    RULE: Không log token, chỉ audit decision
    
    Supports auth methods:
    1. JWT Bearer Token (Authorization: Bearer <token>) - token do Catalog phát hành
    2. API Key (X-API-Key: <key>) - cho service-to-service
    
    RULE: Bot KHÔNG verify OAuth token trực tiếp
    
    Returns:
        User context dict với user_id, email, role, auth_method (immutable)
        
    Raises:
        HTTPException: Nếu authentication fails
    """
    # RULE: Reject sớm nếu không có auth header
    authorization = request.headers.get("Authorization")
    api_key = request.headers.get(AuthConfig.API_KEY_HEADER)
    
    if not authorization and not api_key:
        # RULE: Audit - không có auth được cung cấp
        logger.info("Authentication failed: no credentials provided", extra={
            "event": "auth_failure",
            "reason": "no_credentials",
            "path": request.url.path,
            "method": request.method,
        })
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide JWT token (Authorization: Bearer <token>) or API key (X-API-Key: <key>)",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Try JWT Bearer Token (Catalog token)
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "").strip()
        
        if not token:
            logger.info("Authentication failed: empty token", extra={
                "event": "auth_failure",
                "reason": "empty_token",
                "path": request.url.path,
            })
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token is required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        try:
            # RULE: Chỉ verify JWT token do Catalog phát hành
            if AuthConfig.ENABLE_JWT_AUTH:
                # RULE: validate_jwt_token là async (fetch JWKS)
                payload = await auth_service.validate_jwt_token(token)
                user_context = payload.to_user_context()
                
                # RULE: Audit success (không log token)
                logger.info("Authentication successful: JWT token validated", extra={
                    "event": "auth_success",
                    "auth_method": "jwt",
                    "user_id": user_context["user_id"],
                    "path": request.url.path,
                })
                
                return user_context
            else:
                raise AuthenticationError("JWT authentication is disabled")
                
        except AuthenticationError as e:
            # RULE: Audit failure (không log token)
            logger.info(f"Authentication failed: {str(e)}", extra={
                "event": "auth_failure",
                "reason": str(e),
                "auth_method": "jwt",
                "path": request.url.path,
            })
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=str(e),
                headers={"WWW-Authenticate": "Bearer"},
            )
    
    # Try API Key (service-to-service)
    if api_key:
        try:
            # RULE: Service-to-service KHÔNG dùng user token
            if AuthConfig.ENABLE_API_KEY_AUTH:
                context = auth_service.validate_api_key(api_key)
                user_context_dict = context.to_dict()
                
                # RULE: Audit success (không log API key)
                logger.info("Authentication successful: API key validated", extra={
                    "event": "auth_success",
                    "auth_method": "api_key",
                    "service_id": user_context_dict["user_id"],
                    "path": request.url.path,
                })
                
                return user_context_dict
            else:
                raise AuthenticationError("API key authentication is disabled")
                
        except AuthenticationError as e:
            # RULE: Audit failure (không log API key)
            logger.info(f"Authentication failed: {str(e)}", extra={
                "event": "auth_failure",
                "reason": str(e),
                "auth_method": "api_key",
                "path": request.url.path,
            })
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=str(e),
            )
    
    # Should not reach here, but just in case
    logger.info("Authentication failed: invalid credentials format", extra={
        "event": "auth_failure",
        "reason": "invalid_format",
        "path": request.url.path,
    })
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid authentication format",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_optional_auth(request: Request) -> Optional[Dict[str, Any]]:
    """
    Get user context nếu authenticated, return None nếu không
    
    Dùng cho endpoints có thể hoạt động với hoặc không có auth
    
    RULE: Audit nhưng không fail nếu không có auth
    
    Returns:
        User context dict nếu authenticated, None nếu không
    """
    try:
        return await authenticate_request(request)
    except HTTPException:
        # RULE: Không audit cho optional auth failure
        return None


def require_role(allowed_roles: list[str]):
    """
    Dependency factory để require specific roles
    
    RULE: RBAC enforce ở resource, không ở UI
    RULE: Default deny - không match role → reject
    
    Usage:
        @app.get("/admin")
        async def admin_endpoint(user: dict = Depends(require_role(["admin"]))):
            ...
    
    Args:
        allowed_roles: List các roles được phép
        
    Returns:
        Dependency function để check role
    """
    async def role_checker(request: Request) -> Dict[str, Any]:
        user_context = await authenticate_request(request)
        
        # RULE: Role chỉ lấy từ token, không trust từ client
        user_role = user_context.get("role")
        if user_role not in allowed_roles:
            # RULE: Audit permission denied
            logger.info("Permission denied: insufficient role", extra={
                "event": "permission_denied",
                "user_id": user_context.get("user_id"),
                "user_role": user_role,
                "required_roles": allowed_roles,
                "path": request.url.path,
            })
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {allowed_roles}",
            )
        
        return user_context
    
    return role_checker

