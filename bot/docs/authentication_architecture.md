# 🔐 Authentication Architecture - Bot Service

## 📋 Tổng quan

Bot service cần một hệ thống authentication linh hoạt, dễ tích hợp với:
- **Catalog Service** (đã có JWT)
- **Web/Mobile Applications**
- **Third-party Services**
- **Service-to-Service Communication**

## 🎯 Yêu cầu

1. **Tương thích với Catalog Service**: Dùng chung JWT secret và format
2. **Multiple Auth Methods**: Hỗ trợ nhiều phương thức xác thực
3. **Dễ tích hợp**: Client chỉ cần gửi token trong header
4. **Stateless**: Không cần session storage
5. **Scalable**: Dễ mở rộng cho nhiều clients

## 🏗️ Kiến trúc

### 1. Multi-Auth Strategy

```
┌─────────────────────────────────────────┐
│         Client Request                   │
│  (JWT Token / API Key / OAuth Token)     │
└──────────────┬──────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────┐
│      Auth Middleware (FastAPI)          │
│  ┌──────────────────────────────────┐  │
│  │  1. Extract Token from Header    │  │
│  │  2. Detect Auth Method            │  │
│  │  3. Validate Token                │  │
│  │  4. Extract User Context          │  │
│  └──────────────────────────────────┘  │
└──────────────┬──────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────┐
│      Auth Service (Port)                │
│  ┌──────────────────────────────────┐  │
│  │  - JWT Validator                 │  │
│  │  - API Key Validator             │  │
│  │  - OAuth Token Validator         │  │
│  │  - User Context Builder          │  │
│  └──────────────────────────────────┘  │
└──────────────┬──────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────┐
│      Router Handler                     │
│  (Nhận user_id đã được verify)         │
└─────────────────────────────────────────┘
```

### 2. Auth Methods

#### 2.1. JWT Bearer Token (Primary)
- **Format**: `Authorization: Bearer <token>`
- **Use Case**: Web apps, Mobile apps, Catalog service
- **Token Source**: Catalog service hoặc Bot service tự generate
- **Validation**: Verify signature với shared JWT secret

#### 2.2. API Key (Service-to-Service)
- **Format**: `X-API-Key: <api_key>`
- **Use Case**: Service-to-service communication
- **Storage**: Database hoặc Redis
- **Validation**: Check API key trong database/Redis

#### 2.3. OAuth2 Token (Third-party)
- **Format**: `Authorization: Bearer <oauth_token>`
- **Use Case**: Third-party integrations
- **Validation**: Validate với OAuth provider (Azure, Google, etc.)

## 📦 Implementation

### 1. Shared JWT Configuration

```python
# bot/backend/shared/auth_config.py
import os
from typing import Optional

class AuthConfig:
    """Shared authentication configuration"""
    
    # JWT Configuration (shared với Catalog)
    JWT_SECRET: str = os.getenv("JWT_SECRET", "")
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRES_IN: str = "7d"  # 7 days
    
    # API Key Configuration
    API_KEY_HEADER: str = "X-API-Key"
    API_KEY_PREFIX: str = "pnj_"  # API keys start with "pnj_"
    
    # OAuth Configuration
    OAUTH_PROVIDERS: list[str] = ["azure", "google"]
    
    # Catalog Service Integration
    CATALOG_SERVICE_URL: Optional[str] = os.getenv("CATALOG_SERVICE_URL")
    CATALOG_VALIDATE_TOKEN_ENDPOINT: str = "/api/v1/auth/validate-token"
    
    @classmethod
    def validate(cls):
        """Validate configuration"""
        if not cls.JWT_SECRET:
            raise ValueError("JWT_SECRET is required")
        if len(cls.JWT_SECRET) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
```

### 2. JWT Payload Type (Shared với Catalog)

```python
# bot/backend/schemas/auth_types.py
from typing import Optional
from dataclasses import dataclass
from enum import Enum

class UserRole(str, Enum):
    """User roles (shared với Catalog)"""
    USER = "user"
    ADMIN = "admin"
    SELLER = "seller"

@dataclass
class JWTPayload:
    """JWT Payload structure (shared với Catalog)"""
    userId: str
    email: str
    role: UserRole
    iat: Optional[int] = None  # Issued at
    exp: Optional[int] = None  # Expires at
    
    def to_user_context(self) -> dict:
        """Convert to user context for router"""
        return {
            "user_id": self.userId,
            "email": self.email,
            "role": self.role.value,
        }
```

### 3. Auth Service (Port)

```python
# bot/backend/infrastructure/auth_service.py
import jwt
from typing import Optional, Dict, Any
from ..shared.auth_config import AuthConfig
from ..schemas.auth_types import JWTPayload, UserRole
from ..shared.exceptions import AuthenticationError

class AuthService:
    """Authentication service - validates tokens and extracts user context"""
    
    def __init__(self):
        self.jwt_secret = AuthConfig.JWT_SECRET
        self.jwt_algorithm = AuthConfig.JWT_ALGORITHM
    
    def validate_jwt_token(self, token: str) -> JWTPayload:
        """
        Validate JWT token and return payload
        
        Args:
            token: JWT token string
            
        Returns:
            JWTPayload with user information
            
        Raises:
            AuthenticationError: If token is invalid or expired
        """
        try:
            payload = jwt.decode(
                token,
                self.jwt_secret,
                algorithms=[self.jwt_algorithm]
            )
            
            return JWTPayload(
                userId=payload["userId"],
                email=payload["email"],
                role=UserRole(payload["role"]),
                iat=payload.get("iat"),
                exp=payload.get("exp"),
            )
        except jwt.ExpiredSignatureError:
            raise AuthenticationError("Token has expired")
        except jwt.InvalidTokenError as e:
            raise AuthenticationError(f"Invalid token: {str(e)}")
    
    def validate_api_key(self, api_key: str) -> Dict[str, Any]:
        """
        Validate API key (for service-to-service)
        
        Args:
            api_key: API key string
            
        Returns:
            User context dict
            
        Raises:
            AuthenticationError: If API key is invalid
        """
        # TODO: Implement API key validation
        # Check in database or Redis
        # For now, return mock data
        if not api_key.startswith(AuthConfig.API_KEY_PREFIX):
            raise AuthenticationError("Invalid API key format")
        
        # In production: Query database/Redis
        # For now: Mock validation
        return {
            "user_id": "service_user",
            "email": "service@pnj-hub.local",
            "role": "service",
        }
    
    async def validate_oauth_token(self, token: str, provider: str) -> Dict[str, Any]:
        """
        Validate OAuth token with external provider
        
        Args:
            token: OAuth token
            provider: OAuth provider (azure, google)
            
        Returns:
            User context dict
        """
        # TODO: Implement OAuth validation
        # Call OAuth provider's user info endpoint
        raise NotImplementedError("OAuth validation not implemented yet")
    
    def extract_user_context(self, auth_method: str, token: str) -> Dict[str, Any]:
        """
        Extract user context based on auth method
        
        Args:
            auth_method: 'jwt', 'api_key', 'oauth'
            token: Token string
            
        Returns:
            User context dict
        """
        if auth_method == "jwt":
            payload = self.validate_jwt_token(token)
            return payload.to_user_context()
        elif auth_method == "api_key":
            return self.validate_api_key(token)
        elif auth_method == "oauth":
            # Extract provider from token or header
            return self.validate_oauth_token(token, "azure")
        else:
            raise AuthenticationError(f"Unknown auth method: {auth_method}")
```

### 4. Auth Middleware (FastAPI)

```python
# bot/backend/interface/middleware/auth_middleware.py
from fastapi import Request, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional, Dict, Any
from ..infrastructure.auth_service import AuthService
from ..shared.exceptions import AuthenticationError

security = HTTPBearer(auto_error=False)
auth_service = AuthService()

async def authenticate_request(request: Request) -> Dict[str, Any]:
    """
    Authenticate request and return user context
    
    Supports multiple auth methods:
    1. JWT Bearer Token (Authorization: Bearer <token>)
    2. API Key (X-API-Key: <key>)
    3. OAuth Token (Authorization: Bearer <token>)
    
    Returns:
        User context dict with user_id, email, role
        
    Raises:
        HTTPException: If authentication fails
    """
    # Try JWT Bearer Token first
    authorization = request.headers.get("Authorization")
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "")
        try:
            # Try JWT validation
            payload = auth_service.validate_jwt_token(token)
            return payload.to_user_context()
        except AuthenticationError:
            # If JWT fails, might be OAuth token
            # For now, re-raise (OAuth not implemented yet)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token"
            )
    
    # Try API Key
    api_key = request.headers.get("X-API-Key")
    if api_key:
        try:
            return auth_service.validate_api_key(api_key)
        except AuthenticationError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API key"
            )
    
    # No authentication provided
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )

def get_optional_auth(request: Request) -> Optional[Dict[str, Any]]:
    """
    Get user context if authenticated, return None if not
    
    Use for endpoints that work with or without auth
    """
    try:
        return await authenticate_request(request)
    except HTTPException:
        return None
```

### 5. Update API Endpoint

```python
# bot/backend/interface/api.py
from fastapi import FastAPI, Request, Depends, HTTPException
from ..interface.middleware.auth_middleware import authenticate_request, get_optional_auth
from ..shared.logger import logger

@app.post("/api/v1/router/route")
async def route_request(
    request: Request,
    body: dict,
    user_context: dict = Depends(authenticate_request)  # ✅ Auth required
):
    """
    Main routing endpoint (requires authentication)
    
    Request body:
    {
        "message": "string",
        "session_id": "string (optional)"
    }
    
    Headers:
    - Authorization: Bearer <jwt_token>  (from Catalog service)
    - X-API-Key: <api_key>  (for service-to-service)
    """
    try:
        # Extract user_id from authenticated context (not from body!)
        user_id = user_context["user_id"]
        
        raw_message = body.get("message", "")
        session_id = body.get("session_id")
        
        # Validate input
        if not raw_message or not raw_message.strip():
            raise HTTPException(
                status_code=400,
                detail="message is required and non-empty"
            )
        
        # Handle request with verified user_id
        response = await api_handler.handle_request(
            raw_message=raw_message,
            user_id=user_id,  # ✅ From auth, not from body
            session_id=session_id,
            metadata={
                "platform": body.get("platform", "api"),
                "ip": request.client.host if request.client else None,
                "auth_method": user_context.get("auth_method", "jwt"),
            }
        )
        
        return JSONResponse(content=response)
        
    except Exception as e:
        logger.error(f"Error in route_request: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/api/v1/config")
async def get_config(
    user_context: Optional[dict] = Depends(get_optional_auth)  # ✅ Optional auth
):
    """Get router configuration (public endpoint, optional auth)"""
    config_dict = config.to_dict()
    
    # Add user-specific config if authenticated
    if user_context:
        config_dict["user_id"] = user_context["user_id"]
    
    return config_dict
```

## 🔗 Integration với Catalog Service

### Option 1: Shared JWT Secret (Recommended)

```python
# .env (Bot Service)
JWT_SECRET=<same_secret_as_catalog>  # ✅ Dùng chung secret

# Catalog Service sẽ generate token
# Bot Service sẽ validate token với cùng secret
```

**Flow:**
1. User login vào Catalog → Catalog generate JWT token
2. Frontend gửi JWT token trong header khi call Bot API
3. Bot validate token với shared secret
4. Bot extract user_id từ token payload

### Option 2: Token Validation Endpoint

```python
# bot/backend/infrastructure/auth_service.py
import httpx
from ..shared.auth_config import AuthConfig

class AuthService:
    async def validate_token_with_catalog(self, token: str) -> JWTPayload:
        """
        Validate token by calling Catalog service
        
        Use when JWT secrets are different
        """
        if not AuthConfig.CATALOG_SERVICE_URL:
            # Fallback to local validation
            return self.validate_jwt_token(token)
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{AuthConfig.CATALOG_SERVICE_URL}{AuthConfig.CATALOG_VALIDATE_TOKEN_ENDPOINT}",
                headers={"Authorization": f"Bearer {token}"},
                timeout=5.0
            )
            
            if response.status_code == 200:
                data = response.json()
                return JWTPayload(
                    userId=data["userId"],
                    email=data["email"],
                    role=UserRole(data["role"]),
                )
            else:
                raise AuthenticationError("Token validation failed")
```

## 📝 Usage Examples

### 1. Catalog Service Integration

```typescript
// catalog/frontend/src/services/bot.service.ts
import apiClient from '../shared/api/client';

export async function sendMessageToBot(message: string, sessionId?: string) {
  // JWT token tự động được thêm vào header bởi apiClient
  const response = await apiClient.post('/api/v1/router/route', {
    message,
    session_id: sessionId,
  });
  
  return response;
}
```

### 2. Direct API Call với JWT

```bash
# Get token from Catalog service
TOKEN=$(curl -X POST http://localhost:3001/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"password"}' \
  | jq -r '.token')

# Call Bot API với token
curl -X POST http://localhost:8386/api/v1/router/route \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Tôi muốn xem phép của tôi",
    "session_id": "optional-session-id"
  }'
```

### 3. Service-to-Service với API Key

```python
# Another service calling Bot API
import httpx

async def call_bot_api(message: str):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://bot-service:8386/api/v1/router/route",
            headers={
                "X-API-Key": "pnj_service_key_12345",
                "Content-Type": "application/json",
            },
            json={
                "message": message,
            },
            timeout=30.0
        )
        return response.json()
```

## 🔒 Security Best Practices

1. **JWT Secret**: 
   - Dùng secret mạnh (ít nhất 32 ký tự)
   - Không commit secret vào code
   - Rotate secret định kỳ

2. **Token Expiration**:
   - JWT token có expiration (7 days)
   - Client cần refresh token khi hết hạn

3. **HTTPS Only**:
   - Production phải dùng HTTPS
   - Không gửi token qua HTTP

4. **Rate Limiting**:
   - Giới hạn số request per user
   - Prevent brute force attacks

5. **API Key Management**:  
   - Store API keys trong database
   - Có thể revoke keys
   - Log API key usage

## 📊 Database Schema (Optional - cho API Keys)

```sql
-- Table để lưu API keys (nếu cần)
CREATE TABLE api_keys (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    key_hash VARCHAR(255) NOT NULL UNIQUE,  -- Hashed API key
    service_name VARCHAR(100) NOT NULL,
    user_id UUID,  -- Optional: link to user
    permissions JSONB DEFAULT '{}',
    is_active BOOLEAN DEFAULT true,
    expires_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    last_used_at TIMESTAMP,
    
    INDEX idx_key_hash (key_hash),
    INDEX idx_service_name (service_name),
    INDEX idx_user_id (user_id)
);
```

## 🚀 Migration Plan

1. **Phase 1**: Implement JWT validation (shared secret với Catalog)
2. **Phase 2**: Add API key support (service-to-service)
3. **Phase 3**: Add OAuth support (third-party)
4. **Phase 4**: Add token refresh mechanism
5. **Phase 5**: Add rate limiting per user

## ✅ Checklist

- [ ] Implement AuthConfig với JWT secret
- [ ] Implement AuthService với JWT validation
- [ ] Implement AuthMiddleware cho FastAPI
- [ ] Update API endpoint để dùng auth middleware
- [ ] Test với Catalog service JWT tokens
- [ ] Add API key support (optional)
- [ ] Add rate limiting
- [ ] Update documentation
- [ ] Security audit

