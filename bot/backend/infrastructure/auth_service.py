"""
Authentication Service - Validates tokens and extracts user context

Tuân thủ authen_rules.txt:
- Bot chỉ verify token do Catalog phát hành
- JWT phải có aud và iss bắt buộc
- Không log token
- Verify với JWKS endpoint (RS256), không dùng shared secret
"""
import jwt
from typing import Optional, Dict, Any
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend
from ..shared.auth_config import AuthConfig
from ..schemas.auth_types import JWTPayload, UserRole, UserContext
from ..shared.exceptions import AuthenticationError
from ..shared.logger import logger
from .jwks_client import jwks_client


class AuthService:
    """
    Authentication service - validates tokens and extracts user context
    
    RULE: Bot chỉ verify token do Catalog phát hành
    RULE: Không verify Google/Azure token trực tiếp
    RULE: JWT phải có aud và iss bắt buộc
    RULE: Verify với JWKS endpoint (RS256), không dùng shared secret
    """
    
    def __init__(self):
        # RULE: Không dùng shared secret, verify với JWKS (RS256)
        self.required_aud = AuthConfig.JWT_REQUIRED_AUD
        self.required_iss = AuthConfig.JWT_REQUIRED_ISS
    
    async def validate_jwt_token(self, token: str) -> JWTPayload:
        """
        Validate JWT token do Catalog phát hành và return payload
        
        RULE: Chỉ verify token do Catalog phát hành
        RULE: JWT phải có aud và iss bắt buộc
        RULE: Không log token
        RULE: Verify với JWKS endpoint (RS256), không dùng shared secret
        
        Args:
            token: JWT token string (KHÔNG log giá trị này)
            
        Returns:
            JWTPayload with user information
            
        Raises:
            AuthenticationError: If token is invalid or expired
        """
        if not AuthConfig.ENABLE_JWT_AUTH:
            raise AuthenticationError("JWT authentication is disabled")
        
        try:
            # RULE: Decode header để lấy kid (Key ID)
            unverified = jwt.decode(token, options={"verify_signature": False})
            header = jwt.get_unverified_header(token)
            kid = header.get("kid")
            
            if not kid:
                raise AuthenticationError("Token missing kid in header")
            
            # RULE: Get public key từ JWKS endpoint
            public_key_pem = await jwks_client.get_public_key(kid)
            public_key = serialization.load_pem_public_key(
                public_key_pem.encode('utf-8'),
                backend=default_backend()
            )
            
            # RULE: Verify JWT với public key (RS256)
            payload = jwt.decode(
                token,
                public_key,
                algorithms=["RS256"],  # RULE: RS256, không dùng HS256
                audience=self.required_aud,  # RULE: aud bắt buộc
                issuer=self.required_iss,     # RULE: iss bắt buộc (catalog-auth)
            )
            
            # Extract required fields
            # RULE: sub = internal user_id (NOT email, NOT google sub)
            user_id = payload.get("sub")  # RULE: sub là user_id
            email = payload.get("email")  # Optional, có thể không có
            role_str = payload.get("role")
            aud = payload.get("aud")
            iss = payload.get("iss")
            
            # Validate required fields
            if not user_id:
                raise AuthenticationError("Token payload missing sub (user_id)")
            if not role_str:
                raise AuthenticationError("Token payload missing role")
            
            # RULE: aud và iss phải match với config
            if aud != self.required_aud:
                raise AuthenticationError(f"Invalid token audience: expected {self.required_aud}, got {aud}")
            if iss != self.required_iss:
                raise AuthenticationError(f"Invalid token issuer: expected {self.required_iss}, got {iss}")
            
            return JWTPayload(
                userId=user_id,  # RULE: sub = user_id
                email=email or "",  # Optional field
                role=UserRole(role_str),
                aud=aud,
                iss=iss,
                iat=payload.get("iat"),
                exp=payload.get("exp"),
            )
        except jwt.ExpiredSignatureError:
            # RULE: Audit nhưng không log token
            logger.info("JWT token validation failed: token expired", extra={"event": "auth_failure", "reason": "expired"})
            raise AuthenticationError("Token has expired")
        except jwt.InvalidAudienceError:
            logger.info("JWT token validation failed: invalid audience", extra={"event": "auth_failure", "reason": "invalid_audience"})
            raise AuthenticationError("Token audience validation failed")
        except jwt.InvalidIssuerError:
            logger.info("JWT token validation failed: invalid issuer", extra={"event": "auth_failure", "reason": "invalid_issuer"})
            raise AuthenticationError("Token issuer validation failed")
        except jwt.InvalidTokenError as e:
            # RULE: Audit nhưng không log token value
            logger.info(f"JWT token validation failed: {str(e)}", extra={"event": "auth_failure", "reason": "invalid_token"})
            raise AuthenticationError("Invalid token")
        except KeyError as e:
            logger.info(f"JWT token payload missing required field: {str(e)}", extra={"event": "auth_failure", "reason": "missing_field"})
            raise AuthenticationError(f"Invalid token payload: missing required field")
    
    def validate_api_key(self, api_key: str) -> UserContext:
        """
        Validate API key (for service-to-service)
        
        RULE: Service-to-service KHÔNG dùng user token
        RULE: Service identity ≠ User identity
        RULE: Không log API key (chỉ log prefix để audit)
        
        Args:
            api_key: API key string (KHÔNG log toàn bộ)
            
        Returns:
            UserContext with service identity (KHÔNG phải user identity)
            
        Raises:
            AuthenticationError: If API key is invalid
        """
        if not AuthConfig.ENABLE_API_KEY_AUTH:
            raise AuthenticationError("API key authentication is disabled")
        
        if not api_key or not api_key.startswith(AuthConfig.API_KEY_PREFIX):
            logger.info("API key validation failed: invalid format", extra={"event": "auth_failure", "reason": "invalid_format"})
            raise AuthenticationError("Invalid API key format")
        
        # TODO: Implement actual API key validation
        # RULE: Check in database (KHÔNG lưu trong Redis vì Redis không phải source of truth)
        # RULE: Redis chỉ dùng để cache, không lưu credential
        # For now, return mock service user
        
        # RULE: Audit nhưng chỉ log prefix, không log toàn bộ key
        api_key_prefix = api_key[:len(AuthConfig.API_KEY_PREFIX) + 4]  # pnj_xxxx
        logger.info("API key authentication successful", extra={
            "event": "auth_success",
            "auth_method": "api_key",
            "api_key_prefix": api_key_prefix
        })
        
        # RULE: Service identity ≠ User identity
        return UserContext(
            user_id="service_user",  # Service identity, không phải user_id thật
            email="service@pnj-hub.local",
            role=UserRole.SERVICE.value,
            auth_method="api_key",
            metadata={"api_key_prefix": api_key_prefix},
        )
    
    # RULE: Bot KHÔNG BAO GIỜ verify OAuth token trực tiếp
    # RULE: Google chỉ dùng ở Catalog Auth, Bot chỉ verify token do Catalog phát hành
    # Method này bị loại bỏ để tuân thủ rules
    
    async def extract_user_context(
        self, 
        auth_method: str, 
        token: str,
        provider: Optional[str] = None
    ) -> UserContext:
        """
        Extract user context based on auth method
        
        RULE: Chỉ hỗ trợ JWT (Catalog token) và API key (service-to-service)
        RULE: KHÔNG hỗ trợ OAuth token trực tiếp
        
        Args:
            auth_method: 'jwt' hoặc 'api_key'
            token: Token string (KHÔNG log)
            provider: Không dùng (OAuth đã bị loại bỏ)
            
        Returns:
            UserContext với user/service information
        """
        if auth_method == "jwt":
            # RULE: validate_jwt_token là async (fetch JWKS)
            payload = await self.validate_jwt_token(token)
            return UserContext(
                user_id=payload.userId,
                email=payload.email,
                role=payload.role.value,
                auth_method="jwt",
            )
        elif auth_method == "api_key":
            # RULE: Service-to-service dùng API key, không dùng user token
            return self.validate_api_key(token)
        else:
            # RULE: OAuth không được hỗ trợ - Bot chỉ verify Catalog token
            raise AuthenticationError(f"Unsupported auth method: {auth_method}. Only 'jwt' (Catalog token) and 'api_key' are supported")


# Global instance
auth_service = AuthService()

