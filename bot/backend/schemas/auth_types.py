"""
Authentication Type Definitions
"""
from typing import Optional
from dataclasses import dataclass
from enum import Enum


class UserRole(str, Enum):
    """User roles (shared với Catalog service)"""
    USER = "user"
    ADMIN = "admin"
    SELLER = "seller"
    SERVICE = "service"  # For service-to-service communication


@dataclass
class JWTPayload:
    """JWT Payload structure (shared với Catalog service)"""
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
            "auth_method": "jwt",
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "JWTPayload":
        """Create JWTPayload from dictionary"""
        return cls(
            userId=data["userId"],
            email=data["email"],
            role=UserRole(data["role"]),
            iat=data.get("iat"),
            exp=data.get("exp"),
        )


@dataclass
class UserContext:
    """User context extracted from authentication"""
    user_id: str
    email: Optional[str] = None
    role: Optional[str] = None
    auth_method: str = "unknown"
    metadata: Optional[dict] = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "user_id": self.user_id,
            "email": self.email,
            "role": self.role,
            "auth_method": self.auth_method,
            "metadata": self.metadata or {},
        }

