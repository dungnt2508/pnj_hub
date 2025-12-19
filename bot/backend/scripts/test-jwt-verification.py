#!/usr/bin/env python3
"""
Test JWT Verification với JWKS

RULE: Bot chỉ verify token do Catalog phát hành
RULE: Verify với JWKS endpoint (RS256)
"""
import asyncio
import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from backend.infrastructure.auth_service import auth_service
from backend.shared.exceptions import AuthenticationError


async def test_jwt_verification():
    """Test JWT verification với JWKS"""
    
    # Get token from environment or argument
    token = os.getenv("JWT_TOKEN") or (sys.argv[1] if len(sys.argv) > 1 else None)
    
    if not token:
        print("❌ Error: JWT_TOKEN environment variable or token argument required")
        print("Usage: python test-jwt-verification.py <jwt_token>")
        print("   or: JWT_TOKEN=<token> python test-jwt-verification.py")
        return
    
    print("🧪 Testing JWT Verification")
    print("=" * 50)
    print(f"Token (first 50 chars): {token[:50]}...")
    print()
    
    try:
        # Verify token
        print("Verifying JWT token...")
        payload = await auth_service.validate_jwt_token(token)
        
        print("✅ Token verified successfully!")
        print()
        print("Payload:")
        print(f"  - user_id (sub): {payload.userId}")
        print(f"  - email: {payload.email}")
        print(f"  - role: {payload.role.value}")
        print(f"  - iss: {payload.iss}")
        print(f"  - aud: {payload.aud}")
        print(f"  - exp: {payload.exp}")
        print(f"  - iat: {payload.iat}")
        print()
        
        # Test user context extraction
        user_context = payload.to_user_context()
        print("User Context:")
        for key, value in user_context.items():
            print(f"  - {key}: {value}")
        
    except AuthenticationError as e:
        print(f"❌ Authentication failed: {e}")
        return 1
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(test_jwt_verification())
    sys.exit(exit_code)

