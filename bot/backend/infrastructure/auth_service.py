"""
Authentication Service - Validates tokens and extracts user context
"""
import jwt
from typing import Optional, Dict, Any
from ..shared.auth_config import AuthConfig
from ..schemas.auth_types import JWTPayload, UserRole, UserContext
from ..shared.exceptions import AuthenticationError
from ..shared.logger import logger


class AuthService:
    """Authentication service - validates tokens and extracts user context"""
    
    def __init__(self):
        self.jwt_secret = AuthConfig.get_jwt_secret() if AuthConfig.ENABLE_JWT_AUTH else None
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
        if not AuthConfig.ENABLE_JWT_AUTH:
            raise AuthenticationError("JWT authentication is disabled")
        
        if not self.jwt_secret:
            raise AuthenticationError("JWT secret is not configured")
        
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
            logger.warning(f"Invalid JWT token: {str(e)}")
            raise AuthenticationError(f"Invalid token: {str(e)}")
        except KeyError as e:
            logger.warning(f"Missing required field in JWT payload: {str(e)}")
            raise AuthenticationError(f"Invalid token payload: missing {str(e)}")
    
    def validate_api_key(self, api_key: str) -> UserContext:
        """
        Validate API key (for service-to-service)
        
        Args:
            api_key: API key string
            
        Returns:
            UserContext with service user info
            
        Raises:
            AuthenticationError: If API key is invalid
        """
        if not AuthConfig.ENABLE_API_KEY_AUTH:
            raise AuthenticationError("API key authentication is disabled")
        
        if not api_key.startswith(AuthConfig.API_KEY_PREFIX):
            raise AuthenticationError("Invalid API key format")
        
        # TODO: Implement actual API key validation
        # Check in database or Redis
        # For now, return mock service user
        logger.info(f"API key authentication (not fully implemented): {api_key[:10]}...")
        
        return UserContext(
            user_id="service_user",
            email="service@pnj-hub.local",
            role=UserRole.SERVICE.value,
            auth_method="api_key",
            metadata={"api_key_prefix": api_key[:10]},
        )
    
    async def validate_oauth_token(self, token: str, provider: str = "azure") -> UserContext:
        """
        Validate OAuth token with external provider
        
        Args:
            token: OAuth token
            provider: OAuth provider (azure, google)
            
        Returns:
            UserContext with user info
            
        Raises:
            AuthenticationError: If OAuth validation fails
        """
        if not AuthConfig.ENABLE_OAUTH_AUTH:
            raise AuthenticationError("OAuth authentication is disabled")
        
        # TODO: Implement OAuth validation
        # Call OAuth provider's user info endpoint
        raise NotImplementedError("OAuth validation not implemented yet")
    
    def extract_user_context(
        self, 
        auth_method: str, 
        token: str,
        provider: Optional[str] = None
    ) -> UserContext:
        """
        Extract user context based on auth method
        
        Args:
            auth_method: 'jwt', 'api_key', 'oauth'
            token: Token string
            provider: OAuth provider (only for oauth method)
            
        Returns:
            UserContext with user information
        """
        if auth_method == "jwt":
            payload = self.validate_jwt_token(token)
            return UserContext(
                user_id=payload.userId,
                email=payload.email,
                role=payload.role.value,
                auth_method="jwt",
            )
        elif auth_method == "api_key":
            return self.validate_api_key(token)
        elif auth_method == "oauth":
            # Extract provider from parameter or token
            return self.validate_oauth_token(token, provider or "azure")
        else:
            raise AuthenticationError(f"Unknown auth method: {auth_method}")


# Global instance
auth_service = AuthService()

