"""
FastAPI Application Entry Point
"""
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from pathlib import Path
import uvicorn
import os

from .api_handler import APIHandler
from .multi_tenant_bot_api import MultiTenantBotAPI
from .handlers.embed_init_handler import setup_test_data
from ..shared.logger import logger
from ..shared.config import config
from ..infrastructure.redis_client import redis_client
from ..infrastructure.ai_provider import AIProvider


# Create FastAPI app
app = FastAPI(
    title="PNJ Hub - Global Router System",
    description="Intelligent routing system with 3-layer architecture",
    version="1.0.0",
)

# CORS middleware
# Allow catalog frontend and other origins
cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:3001").split(",")
# Also allow any origin for web embed (will be validated per-tenant)
cors_origins.append("*")  # For web embed - origin validation happens in handler
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize API handler
api_handler = APIHandler()

# Initialize multi-tenant bot API
multi_tenant_api = MultiTenantBotAPI()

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
        
        # Setup test data for multi-tenant (development only)
        env = os.getenv("ENVIRONMENT", "development").lower()
        if env in ["dev", "development"]:
            try:
                setup_test_data()
                logger.info("Test tenant data setup completed in startup")
            except Exception as e:
                logger.warning(f"Failed to setup test data in startup: {e}", exc_info=True)
        
        # Initialize multi-tenant bot API
        logger.info("Multi-tenant bot API initialized")
        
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


@app.get("/api/v1/config")
async def get_config():
    """
    Get router configuration (non-sensitive)
    
    Public endpoint - no authentication required.
    """
    return {
        "embedding_threshold": config.EMBEDDING_THRESHOLD,
        "llm_threshold": config.LLM_THRESHOLD,
        "max_message_length": config.MAX_MESSAGE_LENGTH,
        "enable_llm_fallback": config.ENABLE_LLM_FALLBACK,
        "authenticated": False,  # Always false for public endpoint
    }


# ========================================================================
# MULTI-TENANT BOT API ENDPOINTS
# ========================================================================

@app.post("/embed/init")
async def embed_init(request: Request):
    """
    POST /embed/init
    
    Initialize web embed session and issue JWT token.
    
    Headers:
    - Origin: Required (validated against tenant whitelist)
    
    Body:
    {
        "site_id": "catalog-001",
        "platform": "web",
        "user_data": {}  # optional
    }
    """
    result = await multi_tenant_api.embed_init(request)
    
    # Handle error responses
    if result.get("error"):
        status_code = result.get("status_code", 500)
        return JSONResponse(
            content={"error": True, "message": result.get("message", "Internal server error")},
            status_code=status_code
        )
    
    return JSONResponse(content=result)


@app.post("/bot/message")
async def bot_message(request: Request):
    """
    POST /bot/message
    
    Send message to bot (requires JWT authentication).
    
    Headers:
    - Authorization: Bearer <jwt_token>
    - Origin: Required (validated against token)
    
    Query Params:
    - tenant_id: Tenant ID (required for now)
    
    Body:
    {
        "message": "Tôi còn bao nhiêu ngày phép?",
        "sessionId": "session-abc123",  # optional
        "attachments": []  # optional
    }
    """
    result = await multi_tenant_api.bot_message(request)
    
    # Handle error responses
    if result.get("error"):
        status_code = result.get("status_code", 500)
        return JSONResponse(
            content={"error": True, "message": result.get("message", "Internal server error")},
            status_code=status_code
        )
    
    return JSONResponse(content=result)


@app.get("/embed.js")
async def serve_embed_js():
    """
    GET /embed.js
    
    Serve the bot embed JavaScript file.
    """
    # Get path to embed.js file (in bot root directory)
    bot_root = Path(__file__).parent.parent.parent
    embed_js_path = bot_root / "embed.js"
    
    if not embed_js_path.exists():
        logger.error(f"embed.js not found at {embed_js_path}")
        raise HTTPException(status_code=404, detail="embed.js not found")
    
    # In development, disable cache for easier testing
    # In production, enable cache with max-age
    cache_control = "no-cache, no-store, must-revalidate" if os.getenv("ENVIRONMENT", "dev") in ["dev", "development"] else "public, max-age=3600"
    
    return FileResponse(
        path=embed_js_path,
        media_type="application/javascript",
        headers={
            "Cache-Control": cache_control,
        }
    )


if __name__ == "__main__":
    uvicorn.run(
        "backend.interface.api:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", 8386)),
        reload=os.getenv("RELOAD", "false").lower() == "true",
    )

