"""
FastAPI Application Entry Point
"""
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
import os
from typing import Optional, Dict, Any

from .api_handler import APIHandler
from .middleware.auth_middleware import authenticate_request, get_optional_auth
from ..shared.logger import logger
from ..shared.config import config
from ..shared.exceptions import RouterError, InvalidInputError
from ..infrastructure.redis_client import redis_client
from ..infrastructure.ai_provider import AIProvider


# Create FastAPI app
app = FastAPI(
    title="PNJ Hub - Global Router System",
    description="Intelligent routing system with 3-layer architecture",
    version="1.0.0",
)

# CORS middleware
cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize API handler
api_handler = APIHandler()

# Global AI provider instance (will be closed on shutdown)
_ai_provider: AIProvider = None


@app.on_event("startup")
async def startup_event():
    """Initialize infrastructure on startup"""
    global _ai_provider
    
    try:
        # Connect Redis
        await redis_client.connect()
        logger.info("Infrastructure initialized: Redis connected")
        
        # Initialize AI provider (lazy initialization, no connection needed)
        # We'll create it on first use or here for clarity
        from ..router.steps.embedding_step import EmbeddingClassifierStep
        from ..router.steps.llm_step import LLMClassifierStep
        # AI provider will be initialized when steps are created
        
    except Exception as e:
        logger.error(f"Failed to initialize infrastructure: {e}", exc_info=True)
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Clean up infrastructure on shutdown"""
    global _ai_provider
    
    try:
        # Disconnect Redis
        await redis_client.disconnect()
        logger.info("Infrastructure cleaned up: Redis disconnected")
        
        # Close AI provider if exists
        if _ai_provider:
            await _ai_provider.close()
            
    except Exception as e:
        logger.error(f"Error during shutdown: {e}", exc_info=True)


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    redis_healthy = await redis_client.health_check()
    
    status = "healthy" if redis_healthy else "degraded"
    
    return {
        "status": status,
        "service": "pnj-hub-router",
        "version": "1.0.0",
        "redis": "healthy" if redis_healthy else "unhealthy",
    }


@app.post("/api/v1/router/route")
async def route_request(
    request: Request,
    user_context: Dict[str, Any] = Depends(authenticate_request)
):
    """
    Main routing endpoint (requires authentication).
    
    RULE: user_id chỉ lấy từ auth context (token), không từ request body
    RULE: Service-to-service dùng API key, không dùng user token
    
    Headers:
    - Authorization: Bearer <jwt_token>  (JWT token do Catalog service phát hành)
    - X-API-Key: <api_key>  (cho service-to-service communication, không dùng user token)
    
    Request body:
    {
        "message": "string",
        "session_id": "string (optional)"
    }
    
    Note: user_id/service_id được extract từ authentication context, KHÔNG từ request body.
    """
    try:
        body = await request.json()
        
        # Extract request data
        raw_message = body.get("message", "")
        session_id = body.get("session_id")
        
        # Extract user_id from authenticated context (not from body!)
        user_id = user_context["user_id"]
        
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
                "auth_method": user_context.get("auth_method", "unknown"),
                "user_email": user_context.get("email"),
                "user_role": user_context.get("role"),
            }
        )
        
        return JSONResponse(content=response)
        
    except InvalidInputError as e:
        logger.warning(f"Invalid input: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    
    except RouterError as e:
        logger.error(f"Router error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal routing error")
    
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/v1/config")
async def get_config(
    user_context: Optional[Dict[str, Any]] = Depends(get_optional_auth)
):
    """
    Get router configuration (non-sensitive)
    
    Public endpoint - authentication is optional.
    If authenticated, returns user-specific config.
    """
    config_dict = {
        "embedding_threshold": config.EMBEDDING_THRESHOLD,
        "llm_threshold": config.LLM_THRESHOLD,
        "max_message_length": config.MAX_MESSAGE_LENGTH,
        "enable_llm_fallback": config.ENABLE_LLM_FALLBACK,
    }
    
    # Add user-specific config if authenticated
    if user_context:
        config_dict["user_id"] = user_context.get("user_id")
        config_dict["authenticated"] = True
    else:
        config_dict["authenticated"] = False
    
    return config_dict


if __name__ == "__main__":
    uvicorn.run(
        "backend.interface.api:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", 8386)),
        reload=os.getenv("RELOAD", "false").lower() == "true",
    )

