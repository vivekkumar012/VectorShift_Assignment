import os
import httpx
import json
from urllib.parse import urlencode
from fastapi import Request, HTTPException
from typing import Dict, Any, List, Optional

# HubSpot OAuth Configuration
HUBSPOT_CLIENT_ID = os.getenv("HUBSPOT_CLIENT_ID", "your_test_client_id")
HUBSPOT_CLIENT_SECRET = os.getenv("HUBSPOT_CLIENT_SECRET", "your_test_client_secret")
HUBSPOT_REDIRECT_URI = os.getenv("HUBSPOT_REDIRECT_URI", "http://localhost:8000/oauth/callback/hubspot")
HUBSPOT_SCOPES = [
    "crm.objects.contacts.read",
    "crm.objects.companies.read", 
    "crm.objects.deals.read",
    "tickets"
]

class IntegrationItem:
    def __init__(self, id: str = None, title: str = None, description: str = None, 
                 url: str = None, type: str = None, metadata: Dict = None):
        self.id = id
        self.title = title
        self.description = description
        self.url = url
        self.type = type
        self.metadata = metadata or {}

# In-memory storage for credentials (replace with actual database in production)
credentials_store = {}

async def authorize_hubspot(user_id: str, org_id: str) -> str:
    """Generate HubSpot authorization URL"""
    
    # Store user/org info for callback
    state = f"{user_id}:{org_id}"
    
    auth_params = {
        "client_id": HUBSPOT_CLIENT_ID,
        "redirect_uri": HUBSPOT_REDIRECT_URI,
        "scope": " ".join(HUBSPOT_SCOPES),
        "state": state,
        "response_type": "code"
    }
    
    auth_url = f"https://app.hubspot.com/oauth/authorize?{urlencode(auth_params)}"
    return auth_url

async def oauth2callback_hubspot(request: Request) -> Dict[str, Any]:
    """Handle OAuth callback from HubSpot"""
    
    # Get authorization code and state from callback
    code = request.query_params.get("code")
    state = request.query_params.get("state")
    error = request.query_params.get("error")
    
    if error:
        raise HTTPException(status_code=400, detail=f"OAuth error: {error}")
    
    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing code or state parameter")
    
    # Parse state to get user_id and org_id
    try:
        user_id, org_id = state.split(":")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid state parameter")
    
    # Exchange code for access token
    token_data = {
        "grant_type": "authorization_code",
        "client_id": HUBSPOT_CLIENT_ID,
        "client_secret": HUBSPOT_CLIENT_SECRET,
        "redirect_uri": HUBSPOT_REDIRECT_URI,
        "code": code
    }
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.hubapi.com/oauth/v1/token",
            data=token_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        if response.status_code != 200:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to exchange code for token: {response.text}"
            )
        
        token_info = response.json()
    
    # Store credentials
    credentials = {
        "access_token": token_info["access_token"],
        "refresh_token": token_info["refresh_token"],
        "expires_in": token_info["expires_in"],
        "hub_domain": token_info.get("hub_domain"),
        "hub_id": token_info.get("hub_id")
    }
    
    credentials_store[f"{user_id}:{org_id}"] = credentials
    
    return {
        "success": True,
        "user_id": user_id,
        "org_id": org_id,
        "message": "HubSpot integration authorized successfully"
    }

async def get_hubspot_credentials(user_id: str, org_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve stored HubSpot credentials"""
    
    key = f"{user_id}:{org_id}"
    credentials = credentials_store.get(key)
    
    if not credentials:
        return None
    
    # TODO: Check if token needs refresh based on expires_in
    # For now, return the stored credentials
    return credentials

async def refresh_hubspot_token(refresh_token: str) -> Dict[str, Any]:
    """Refresh HubSpot access token"""
    
    token_data = {
        "grant_type": "refresh_token",
        "client_id": HUBSPOT_CLIENT_ID,
        "client_secret": HUBSPOT_CLIENT_SECRET,
        "refresh_token": refresh_token
    }
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.hubapi.com/oauth/v1/token",
            data=token_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        if response.status_code != 200:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to refresh token: {response.text}"
            )
        
        return response.json()

async def create_integration_item_metadata_object(response_json: Dict[str, Any]) -> Dict[str, Any]:
    """Create metadata object from HubSpot API response"""
    
    metadata = {}
    
    # Extract common fields that might be useful
    if "properties" in response_json:
        properties = response_json["properties"]
        
        # Add common timestamps
        for field in ["createdate", "lastmodifieddate", "hs_lastmodifieddate"]:
            if field in properties and properties[field]:
                metadata[field] = properties[field]
        
        # Add owner information if available
        if "hubspot_owner_id" in properties and properties["hubspot_owner_id"]:
            metadata["owner_id"] = properties["hubspot_owner_id"]
        
        # Add stage/status information
        for field in ["dealstage", "hs_ticket_priority", "lifecyclestage"]:
            if field in properties and properties[field]:
                metadata[field] = properties[field]
    
    # Add object type and ID
    if "id" in response_json:
        metadata["object_id"] = response_json["id"]
    
    if "createdAt" in response_json:
        metadata["created_at"] = response_json["createdAt"]
    
    if "updatedAt" in response_json:
        metadata["updated_at"] = response_json["updatedAt"]
    
    return metadata

async def get_items_hubspot(credentials: Dict[str, Any]) -> List[IntegrationItem]:
    """Fetch items from HubSpot using provided credentials"""
    
    if not credentials or "access_token" not in credentials:
        raise ValueError("Invalid credentials provided")
    
    access_token = credentials["access_token"]
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    items = []
    
    async with httpx.AsyncClient() as client:
        
        # Fetch Contacts
        try:
            contacts_response = await client.get(
                "https://api.hubapi.com/crm/v3/objects/contacts",
                headers=headers,
                params={"limit": 20}
            )
            
            if contacts_response.status_code == 200:
                contacts_data = contacts_response.json()
                
                for contact in contacts_data.get("results", []):
                    properties = contact.get("properties", {})
                    
                    # Create contact item
                    item = IntegrationItem(
                        id=contact.get("id"),
                        title=f"{properties.get('firstname', '')} {properties.get('lastname', '')}".strip() or "Unnamed Contact",
                        description=properties.get("jobtitle", "Contact"),
                        url=f"https://app.hubspot.com/contacts/{credentials.get('hub_id', '')}/contact/{contact.get('id')}",
                        type="contact",
                        metadata=await create_integration_item_metadata_object(contact)
                    )
                    items.append(item)
                    
        except Exception as e:
            print(f"Error fetching contacts: {e}")
        
        # Fetch Companies
        try:
            companies_response = await client.get(
                "https://api.hubapi.com/crm/v3/objects/companies",
                headers=headers,
                params={"limit": 20}
            )
            
            if companies_response.status_code == 200:
                companies_data = companies_response.json()
                
                for company in companies_data.get("results", []):
                    properties = company.get("properties", {})
                    
                    item = IntegrationItem(
                        id=company.get("id"),
                        title=properties.get("name", "Unnamed Company"),
                        description=properties.get("description", "Company"),
                        url=f"https://app.hubspot.com/contacts/{credentials.get('hub_id', '')}/company/{company.get('id')}",
                        type="company",
                        metadata=await create_integration_item_metadata_object(company)
                    )
                    items.append(item)
                    
        except Exception as e:
            print(f"Error fetching companies: {e}")
        
        # Fetch Deals
        try:
            deals_response = await client.get(
                "https://api.hubapi.com/crm/v3/objects/deals",
                headers=headers,
                params={"limit": 20}
            )
            
            if deals_response.status_code == 200:
                deals_data = deals_response.json()
                
                for deal in deals_data.get("results", []):
                    properties = deal.get("properties", {})
                    
                    item = IntegrationItem(
                        id=deal.get("id"),
                        title=properties.get("dealname", "Unnamed Deal"),
                        description=f"Deal - {properties.get('dealstage', 'Unknown Stage')}",
                        url=f"https://app.hubspot.com/contacts/{credentials.get('hub_id', '')}/deal/{deal.get('id')}",
                        type="deal",
                        metadata=await create_integration_item_metadata_object(deal)
                    )
                    items.append(item)
                    
        except Exception as e:
            print(f"Error fetching deals: {e}")
        
        # Fetch Tickets
        try:
            tickets_response = await client.get(
                "https://api.hubapi.com/crm/v3/objects/tickets",
                headers=headers,
                params={"limit": 20}
            )
            
            if tickets_response.status_code == 200:
                tickets_data = tickets_response.json()
                
                for ticket in tickets_data.get("results", []):
                    properties = ticket.get("properties", {})
                    
                    item = IntegrationItem(
                        id=ticket.get("id"),
                        title=properties.get("subject", "Unnamed Ticket"),
                        description=f"Ticket - {properties.get('hs_ticket_priority', 'No Priority')}",
                        url=f"https://app.hubspot.com/contacts/{credentials.get('hub_id', '')}/ticket/{ticket.get('id')}",
                        type="ticket",
                        metadata=await create_integration_item_metadata_object(ticket)
                    )
                    items.append(item)
                    
        except Exception as e:
            print(f"Error fetching tickets: {e}")
    
    return items

# Test function to demonstrate usage
async def test_hubspot_integration():
    """Test function to demonstrate the HubSpot integration"""
    
    # For testing, you would:
    # 1. Call authorize_hubspot to get auth URL
    # 2. User visits URL and authorizes
    # 3. oauth2callback_hubspot processes the callback
    # 4. get_hubspot_credentials retrieves stored credentials
    # 5. get_items_hubspot fetches data
    
    print("HubSpot Integration Test")
    print("======================")
    
    # Example of getting auth URL
    auth_url = await authorize_hubspot("test_user", "test_org")
    print(f"Authorization URL: {auth_url}")
    
    # After OAuth flow completes, you would get items like this:
    # credentials = await get_hubspot_credentials("test_user", "test_org")
    # if credentials:
    #     items = await get_items_hubspot(credentials)
    #     print(f"\nFound {len(items)} items:")
    #     for item in items:
    #         print(f"- {item.type}: {item.title}")
    #         if item.metadata:
    #             print(f"  Metadata: {item.metadata}")
    # else:
    #     print("No credentials found - complete OAuth flow first")

if __name__ == "__main__":
    import asyncio
    asyncio.run(test_hubspot_integration())