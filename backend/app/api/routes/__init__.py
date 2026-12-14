from fastapi import APIRouter

from app.api.routes import attributes, auth, chat, compare, documents, edits, health, mcp_tools, me

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, tags=["auth"])
api_router.include_router(me.router, tags=["me"])
api_router.include_router(documents.router, prefix="/documents", tags=["documents"])
api_router.include_router(chat.router, prefix="/documents", tags=["chat"])
api_router.include_router(edits.router, prefix="/documents", tags=["edits"])
api_router.include_router(attributes.router, prefix="/documents", tags=["attributes"])
api_router.include_router(compare.router, prefix="/documents", tags=["compare"])
api_router.include_router(mcp_tools.router, prefix="/mcp", tags=["mcp"])
