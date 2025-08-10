from fastapi import FastAPI, Form, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
import json
from typing import Union

from integrations.airtable import authorize_airtable, get_items_airtable, oauth2callback_airtable, get_airtable_credentials
from integrations.notion import authorize_notion, get_items_notion, oauth2callback_notion, get_notion_credentials
from integrations.hubspot import authorize_hubspot, get_hubspot_credentials, get_items_hubspot, oauth2callback_hubspot

app = FastAPI(title="Integration API", description="API for managing third-party integrations")

origins = [
    "http://localhost:3000",  # React app address
    "http://localhost:8000",  # Backend for testing
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get('/')
def read_root():
    return {'Ping': 'Pong', 'message': 'Integration API is running'}

@app.get('/health')
def health_check():
    return {
        'status': 'healthy',
        'integrations': ['airtable', 'notion', 'hubspot'],
        'endpoints': {
            'airtable': '/integrations/airtable/',
            'notion': '/integrations/notion/',
            'hubspot': '/integrations/hubspot/'
        }
    }

# ================================
# AIRTABLE INTEGRATION ENDPOINTS
# ================================

@app.post('/integrations/airtable/authorize')
async def authorize_airtable_integration(user_id: str = Form(...), org_id: str = Form(...)):
    try:
        return await authorize_airtable(user_id, org_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Airtable authorization failed: {str(e)}")

@app.get('/integrations/airtable/oauth2callback')
async def oauth2callback_airtable_integration(request: Request):
    try:
        result = await oauth2callback_airtable(request)
        # Redirect to frontend with success message
        return RedirectResponse(
            url=f"http://localhost:3000/integrations?airtable=connected",
            status_code=302
        )
    except Exception as e:
        # Redirect to frontend with error message
        return RedirectResponse(
            url=f"http://localhost:3000/integrations?airtable=error&message={str(e)}",
            status_code=302
        )

@app.post('/integrations/airtable/credentials')
async def get_airtable_credentials_integration(user_id: str = Form(...), org_id: str = Form(...)):
    try:
        return await get_airtable_credentials(user_id, org_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get Airtable credentials: {str(e)}")

@app.post('/integrations/airtable/load')
async def get_airtable_items_integration(credentials: str = Form(...)):
    try:
        # Parse credentials if they're passed as JSON string
        if isinstance(credentials, str):
            credentials = json.loads(credentials)
        return await get_items_airtable(credentials)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid credentials format")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load Airtable items: {str(e)}")

# ================================
# NOTION INTEGRATION ENDPOINTS
# ================================

@app.post('/integrations/notion/authorize')
async def authorize_notion_integration(user_id: str = Form(...), org_id: str = Form(...)):
    try:
        return await authorize_notion(user_id, org_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Notion authorization failed: {str(e)}")

@app.get('/integrations/notion/oauth2callback')
async def oauth2callback_notion_integration(request: Request):
    try:
        result = await oauth2callback_notion(request)
        # Redirect to frontend with success message
        return RedirectResponse(
            url=f"http://localhost:3000/integrations?notion=connected",
            status_code=302
        )
    except Exception as e:
        # Redirect to frontend with error message
        return RedirectResponse(
            url=f"http://localhost:3000/integrations?notion=error&message={str(e)}",
            status_code=302
        )

@app.post('/integrations/notion/credentials')
async def get_notion_credentials_integration(user_id: str = Form(...), org_id: str = Form(...)):
    try:
        return await get_notion_credentials(user_id, org_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get Notion credentials: {str(e)}")

@app.post('/integrations/notion/load')
async def get_notion_items_integration(credentials: str = Form(...)):
    try:
        # Parse credentials if they're passed as JSON string
        if isinstance(credentials, str):
            credentials = json.loads(credentials)
        return await get_items_notion(credentials)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid credentials format")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load Notion items: {str(e)}")

# ================================
# HUBSPOT INTEGRATION ENDPOINTS
# ================================

@app.post('/integrations/hubspot/authorize')
async def authorize_hubspot_integration(user_id: str = Form(...), org_id: str = Form(...)):
    try:
        auth_url = await authorize_hubspot(user_id, org_id)
        return {"auth_url": auth_url, "message": "Visit the authorization URL to connect HubSpot"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"HubSpot authorization failed: {str(e)}")

@app.get('/integrations/hubspot/oauth2callback')
async def oauth2callback_hubspot_integration(request: Request):
    try:
        result = await oauth2callback_hubspot(request)
        # Redirect to frontend with success message
        return RedirectResponse(
            url=f"http://localhost:3000/integrations?hubspot=connected&message=Successfully connected to HubSpot",
            status_code=302
        )
    except Exception as e:
        # Redirect to frontend with error message
        error_message = str(e).replace(" ", "%20")  # URL encode spaces
        return RedirectResponse(
            url=f"http://localhost:3000/integrations?hubspot=error&message={error_message}",
            status_code=302
        )

@app.post('/integrations/hubspot/credentials')
async def get_hubspot_credentials_integration(user_id: str = Form(...), org_id: str = Form(...)):
    try:
        credentials = await get_hubspot_credentials(user_id, org_id)
        if credentials is None:
            raise HTTPException(status_code=404, detail="No HubSpot credentials found for this user")
        
        # Return safe credentials (without sensitive tokens)
        safe_credentials = {
            "connected": True,
            "hub_id": credentials.get("hub_id"),
            "hub_domain": credentials.get("hub_domain"),
            "integration": "hubspot"
        }
        return safe_credentials
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get HubSpot credentials: {str(e)}")

@app.post('/integrations/hubspot/load')
async def get_hubspot_items_integration(credentials: str = Form(...)):
    try:
        # Parse credentials if they're passed as JSON string
        if isinstance(credentials, str):
            credentials = json.loads(credentials)
        
        items = await get_items_hubspot(credentials)
        
        # Convert IntegrationItem objects to dictionaries for JSON response
        items_data = []
        for item in items:
            item_dict = {
                "id": item.id,
                "title": item.title,
                "description": item.description,
                "url": item.url,
                "type": item.type,
                "metadata": item.metadata
            }
            items_data.append(item_dict)
        
        print(f"Loaded {len(items_data)} items from HubSpot:")
        for item in items_data:
            print(f"  - {item['type']}: {item['title']}")
        
        return {
            "items": items_data,
            "count": len(items_data),
            "integration": "hubspot",
            "message": f"Successfully loaded {len(items_data)} items from HubSpot"
        }
        
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid credentials format")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load HubSpot items: {str(e)}")

# Alternative endpoint name for consistency (matches your original naming)
@app.post('/integrations/hubspot/get_hubspot_items')
async def load_hubspot_data_integration(credentials: str = Form(...)):
    """Alternative endpoint for loading HubSpot items (for backward compatibility)"""
    return await get_hubspot_items_integration(credentials)

# ================================
# UTILITY ENDPOINTS
# ================================

@app.get('/integrations/status')
async def get_all_integrations_status(user_id: str, org_id: str):
    """Get status of all integrations for a user"""
    status = {}
    
    # Check Airtable
    try:
        airtable_creds = await get_airtable_credentials(user_id, org_id)
        status['airtable'] = {'connected': airtable_creds is not None}
    except:
        status['airtable'] = {'connected': False}
    
    # Check Notion
    try:
        notion_creds = await get_notion_credentials(user_id, org_id)
        status['notion'] = {'connected': notion_creds is not None}
    except:
        status['notion'] = {'connected': False}
    
    # Check HubSpot
    try:
        hubspot_creds = await get_hubspot_credentials(user_id, org_id)
        status['hubspot'] = {
            'connected': hubspot_creds is not None,
            'hub_id': hubspot_creds.get('hub_id') if hubspot_creds else None
        }
    except:
        status['hubspot'] = {'connected': False}
    
    return status

@app.post('/integrations/disconnect')
async def disconnect_integration(integration: str = Form(...), user_id: str = Form(...), org_id: str = Form(...)):
    """Disconnect a specific integration"""
    try:
        if integration == 'hubspot':
            # Clear HubSpot credentials
            from integrations.hubspot import credentials_store
            key = f"{user_id}:{org_id}"
            if key in credentials_store:
                del credentials_store[key]
            return {"success": True, "message": f"Disconnected from {integration}"}
        else:
            # Handle other integrations as needed
            return {"success": True, "message": f"Disconnect functionality for {integration} not implemented"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to disconnect {integration}: {str(e)}")

# ================================
# ERROR HANDLERS
# ================================

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return {
        "error": exc.detail,
        "status_code": exc.status_code,
        "path": str(request.url)
    }

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    return {
        "error": "Internal server error",
        "message": str(exc),
        "status_code": 500,
        "path": str(request.url)
    }

if __name__ == "__main__":
    import uvicorn
    print("Starting Integration API server...")
    print("Available integrations: Airtable, Notion, HubSpot")
    print("API docs: http://localhost:8000/docs")
    print("Health check: http://localhost:8000/health")
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)