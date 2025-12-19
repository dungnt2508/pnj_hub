"""
JWKS Client for JWT Verification

RULE: Bot chỉ verify token do Catalog phát hành
RULE: Verify với public keys từ JWKS endpoint (RS256)
RULE: Không dùng shared secret
"""
import base64
import httpx
import jwt
from typing import Dict, Optional
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.backends import default_backend
from ..shared.auth_config import AuthConfig
from ..shared.exceptions import AuthenticationError
from ..shared.logger import logger


class JWKSClient:
    """
    JWKS Client để fetch và cache public keys từ Catalog Auth Service
    
    RULE: Fetch public keys từ /.well-known/jwks.json
    RULE: Cache keys để giảm network calls
    """
    
    def __init__(self):
        self.catalog_service_url = AuthConfig.CATALOG_SERVICE_URL
        self.jwks_url = AuthConfig.CATALOG_JWKS_URL
        self.keys_cache: Dict[str, str] = {}  # kid -> public_key_pem
        self.cache_ttl = 3600  # 1 hour
        
        if not self.jwks_url and self.catalog_service_url:
            # Remove trailing slash and add JWKS path
            base_url = self.catalog_service_url.rstrip('/')
            self.jwks_url = f"{base_url}/.well-known/jwks.json"
    
    async def fetch_jwks(self) -> Dict:
        """
        Fetch JWKS từ Catalog service
        
        Returns:
            JWKS dict với keys array
        """
        if not self.jwks_url:
            raise AuthenticationError("Catalog service URL not configured")
        
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(self.jwks_url)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            logger.error(f"Failed to fetch JWKS: {e}", extra={"event": "jwks_fetch_error"})
            raise AuthenticationError("Failed to fetch JWKS from Catalog service")
    
    def jwk_to_pem(self, jwk: Dict) -> str:
        """
        Convert JWK to PEM format
        
        Args:
            jwk: JWK dict với n, e (RSA public key)
            
        Returns:
            PEM formatted public key
        """
        import base64
        
        # Extract RSA components from base64url encoded values
        # JWK uses base64url encoding (without padding)
        def base64url_decode(s: str) -> bytes:
            # Add padding if needed
            padding = 4 - len(s) % 4
            if padding != 4:
                s += '=' * padding
            return base64.urlsafe_b64decode(s)
        
        n_bytes = base64url_decode(jwk['n'])
        e_bytes = base64url_decode(jwk['e'])
        
        n = int.from_bytes(n_bytes, byteorder='big')
        e = int.from_bytes(e_bytes, byteorder='big')
        
        # Build RSA public key
        public_key = rsa.RSAPublicNumbers(e, n).public_key(default_backend())
        
        # Serialize to PEM
        pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        
        return pem.decode('utf-8')
    
    async def get_public_key(self, kid: str) -> str:
        """
        Get public key by kid (Key ID)
        
        Args:
            kid: Key ID from JWT header
            
        Returns:
            PEM formatted public key
        """
        # Check cache first
        if kid in self.keys_cache:
            return self.keys_cache[kid]
        
        # Fetch JWKS
        jwks = await self.fetch_jwks()
        
        # Find key with matching kid
        for key in jwks.get('keys', []):
            if key.get('kid') == kid:
                # Convert JWK to PEM
                public_key_pem = self.jwk_to_pem(key)
                # Cache it
                self.keys_cache[kid] = public_key_pem
                return public_key_pem
        
        raise AuthenticationError(f"Key not found for kid: {kid}")
    
    def clear_cache(self):
        """Clear keys cache"""
        self.keys_cache.clear()


# Global instance
jwks_client = JWKSClient()

