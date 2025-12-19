"""
Shared Authentication Configuration

Tuân thủ authen_rules.txt:
- Catalog Auth Service là trust anchor duy nhất
- Bot chỉ verify token do Catalog phát hành
- JWT phải có aud và iss bắt buộc
"""
import os
from typing import Optional


class AuthConfig:
    """
    Shared authentication configuration
    
    RULE: Catalog Auth Service là authority duy nhất phát hành user token
    RULE: Bot chỉ verify token do Catalog phát hành, KHÔNG verify Google/Azure token trực tiếp
    """
    
    # JWT Configuration
    # RULE: Không dùng shared secret, verify với JWKS (RS256)
    # RULE: Catalog Auth Service phát hành JWT với RS256
    
    # JWT Claims Validation (theo rules: aud và iss bắt buộc)
    # RULE: Internal Access Token là JWT với aud và iss bắt buộc
    JWT_REQUIRED_AUD: str = os.getenv("JWT_REQUIRED_AUD", "bot-service")  # Audience - service nào được accept token này
    JWT_REQUIRED_ISS: str = os.getenv("JWT_REQUIRED_ISS", "catalog-auth")  # Issuer - Catalog Auth Service
    
    # API Key Configuration (cho service-to-service)
    # RULE: Service-to-service KHÔNG dùng user token, dùng API key/client credentials
    API_KEY_HEADER: str = "X-API-Key"
    API_KEY_PREFIX: str = "pnj_"  # API keys start with "pnj_"
    
    # Catalog Service là Trust Anchor duy nhất
    # RULE: Chỉ có MỘT Trust Anchor - Catalog Auth Service
    _catalog_service_url = os.getenv("CATALOG_SERVICE_URL", "http://localhost:3001")
    CATALOG_SERVICE_URL: Optional[str] = _catalog_service_url
    
    # JWKS endpoint để fetch public keys
    CATALOG_JWKS_URL: Optional[str] = os.getenv(
        "CATALOG_JWKS_URL",
        f"{_catalog_service_url}/.well-known/jwks.json" if _catalog_service_url else None
    )
    
    # Enable/Disable auth methods
    ENABLE_JWT_AUTH: bool = os.getenv("ENABLE_JWT_AUTH", "true").lower() == "true"
    ENABLE_API_KEY_AUTH: bool = os.getenv("ENABLE_API_KEY_AUTH", "false").lower() == "true"
    
    # OAuth DISABLED - Bot KHÔNG verify OAuth token trực tiếp
    # RULE: Bot KHÔNG BAO GIỜ tin Google. Google chỉ dùng ở Catalog Auth.
    ENABLE_OAUTH_AUTH: bool = False  # Hardcoded False - không cho phép override
    
    @classmethod
    def validate(cls):
        """
        Validate configuration
        
        RULE: Không cần JWT_SECRET (verify với JWKS)
        RULE: Catalog service URL phải được cấu hình
        """
        # RULE: aud và iss phải được cấu hình
        if cls.ENABLE_JWT_AUTH:
            if not cls.JWT_REQUIRED_AUD:
                raise ValueError("JWT_REQUIRED_AUD is required for JWT validation")
            if not cls.JWT_REQUIRED_ISS:
                raise ValueError("JWT_REQUIRED_ISS is required for JWT validation")
            if not cls.CATALOG_SERVICE_URL:
                raise ValueError("CATALOG_SERVICE_URL is required for JWKS verification")


# Validate on import
try:
    AuthConfig.validate()
except ValueError as e:
    import warnings
    warnings.warn(f"AuthConfig validation warning: {e}", UserWarning)

