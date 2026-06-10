import os
from fastapi import Security, HTTPException, status
from fastapi.security import APIKeyHeader

# Expected header name for the API key
API_KEY_NAME = "X-API-Key"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)

def get_api_key(api_key_header: str = Security(api_key_header)) -> str:
    """
    Validates the API key from the request header against the configured API key.
    """
    expected_api_key = os.environ.get("RAG_API_KEY")
    
    # If no API key is configured, we assume no authentication is required (e.g. dev mode).
    # For a secure single-tenant production deployment, RAG_API_KEY should be set.
    if not expected_api_key:
        return "development_key"

    if api_key_header == expected_api_key:
        return api_key_header
        
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing API Key",
    )
