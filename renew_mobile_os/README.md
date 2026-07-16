# Renew Mobile OS — MVP v0.1

A local phone-reselling operating system built with Python, Streamlit, and SQLite.

## Included
- Dashboard and profit KPIs
- Buy Box with BUY / NEGOTIATE / PASS decisions
- Inventory tracking
- Manual sold-comparable entry
- Live eBay active-listing scanner through the official Browse API
- Local SQLite database

## Important eBay limitation
The public Browse API searches active listings. This MVP uses manual sold comparables plus live active listings.

## Windows setup
1. Install Python 3.12 or newer.
2. Unzip this folder.
3. Double-click `start_windows.bat`.
4. The app opens in your browser.

For eBay scanning, create an eBay Developer Production keyset and add the credentials to `.env`:

```env
EBAY_CLIENT_ID=your_client_id
EBAY_CLIENT_SECRET=your_client_secret
EBAY_MARKETPLACE_ID=EBAY_US
```

Never upload `.env` to GitHub.
