import base64, os, requests
from dotenv import load_dotenv
load_dotenv()
TOKEN_URL="https://api.ebay.com/identity/v1/oauth2/token"
SEARCH_URL="https://api.ebay.com/buy/browse/v1/item_summary/search"
SCOPE="https://api.ebay.com/oauth/api_scope"
class EbayConfigurationError(RuntimeError): pass

def get_application_token():
    cid=os.getenv("EBAY_CLIENT_ID","").strip(); secret=os.getenv("EBAY_CLIENT_SECRET","").strip()
    if not cid or not secret: raise EbayConfigurationError("Add EBAY_CLIENT_ID and EBAY_CLIENT_SECRET to .env")
    basic=base64.b64encode(f"{cid}:{secret}".encode()).decode()
    r=requests.post(TOKEN_URL,headers={"Authorization":f"Basic {basic}","Content-Type":"application/x-www-form-urlencoded"},data={"grant_type":"client_credentials","scope":SCOPE},timeout=30)
    r.raise_for_status(); return r.json()["access_token"]

def search_active_listings(query,limit=30):
    token=get_application_token(); marketplace=os.getenv("EBAY_MARKETPLACE_ID","EBAY_US")
    r=requests.get(SEARCH_URL,headers={"Authorization":f"Bearer {token}","X-EBAY-C-MARKETPLACE-ID":marketplace},params={"q":query,"limit":min(max(limit,1),200)},timeout=30)
    r.raise_for_status(); out=[]
    for item in r.json().get("itemSummaries",[]):
        price=float(item.get("price",{}).get("value",0) or 0); ship=0.0
        so=item.get("shippingOptions") or []
        if so: ship=float(so[0].get("shippingCost",{}).get("value",0) or 0)
        out.append({"ebay_item_id":item.get("itemId"),"title":item.get("title"),"price":price,"shipping":ship,"total_price":round(price+ship,2),"condition_text":item.get("condition"),"item_url":item.get("itemWebUrl"),"seller_username":(item.get("seller") or {}).get("username")})
    return out
