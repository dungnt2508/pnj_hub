"""
Shared Authentication Configuration
"""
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
    
    # Catalog Service Integration (optional)
    CATALOG_SERVICE_URL: Optional[str] = os.getenv("CATALOG_SERVICE_URL")
    CATALOG_VALIDATE_TOKEN_ENDPOINT: str = "/api/v1/auth/validate-token"
    
    # Enable/Disable auth methods
    ENABLE_JWT_AUTH: bool = os.getenv("ENABLE_JWT_AUTH", "true").lower() == "true"
    ENABLE_API_KEY_AUTH: bool = os.getenv("ENABLE_API_KEY_AUTH", "false").lower() == "true"
    ENABLE_OAUTH_AUTH: bool = os.getenv("ENABLE_OAUTH_AUTH", "false").lower() == "true"
    
    @classmethod
    def validate(cls):
        """Validate configuration"""
        if cls.ENABLE_JWT_AUTH and not cls.JWT_SECRET:
            raise ValueError("JWT_SECRET is required when JWT auth is enabled")
        if cls.JWT_SECRET and len(cls.JWT_SECRET) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters for security")
    
    @classmethod
    def get_jwt_secret(cls) -> str:
        """Get JWT secret (validated)"""
        if not cls.JWT_SECRET:
            raise ValueError("JWT_SECRET is not configured")
        return cls.JWT_SECRET


# Validate on import
try:
    AuthConfig.validate()
except ValueError as e:
    import warnings
    warnings.warn(f"AuthConfig validation warning: {e}", UserWarning)

