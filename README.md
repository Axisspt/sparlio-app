# Sparlio App

## Local Setup
1. Install dependencies:
   pip install -r requirements.txt
2. Copy .env.example to .env and fill in your own DATABASE_URL, BREVO_API_KEY, and SENDER_EMAIL.
3. Run the server:
   uvicorn main:app --reload
4. Open http://127.0.0.1:8000 in your browser.

## Market data & “cheaper elsewhere”

List-page **💰 cheaper** tags are powered by `GET /api/cheaper` (see `cheaper_api.py`).

### What is simulated today
| Value | Where |
|-------|--------|
| Shelf prices & Angebote | `services/marketData/simulated.py` (`BASE_PRICES`, chain factors) |
| Stock / availability | Same file (`get_availability` hash + stock bias) |
| Nearby market ring & coords | `SimulatedProvider.list_nearby_markets` (offsets around user address) |
| Opening hours | Mo–Sa 07–21 defaults; Netto `sim-closed-*` forced closed for prefer-open tests |
| Client list prices (row €) | Still `static/pricing-provider.js` for basket/availability UI |

Distances use haversine on those coords. OSM Overpass in `index.html` still feeds the Märkte map list separately.

### Switch / plug in a real source
1. Set env **`MARKET_DATA_PROVIDER=real`** (default: `simulated`).
2. Implement methods on `services/marketData/real.py` (`get_price`, `get_availability`, `get_opening_hours`, `get_distance`, `list_nearby_markets`) — same signatures as `MarketDataProvider` in `base.py`.
3. Optional: `MARKET_DATA_CACHE_TTL` (seconds, default 1800).
4. No UI hardcoding: the List page only renders `/api/cheaper` results (`static/cheaper-elsewhere.js`).

### Tests
```bash
python -m unittest tests.test_cheaper -v
```
