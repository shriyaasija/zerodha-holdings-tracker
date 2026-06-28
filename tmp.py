from kiteconnect import KiteConnect
from src.config import Config

kite = KiteConnect(api_key=Config.KITE_API_KEY)
kite.set_access_token(Config.KITE_ACCESS_TOKEN)

holdings = kite.holdings()
positions = kite.positions()

print('=== HOLDINGS ===', len(holdings))
for h in holdings:
    print(h['tradingsymbol'], 'qty:', h['quantity'])

print()
print('=== POSITIONS (day) ===')
for p in positions['day']:
    print(p['tradingsymbol'], 'qty:', p['quantity'])

print()
print('=== POSITIONS (net) ===')
for p in positions['net']:
    print(p['tradingsymbol'], 'qty:', p['quantity'])