from kiteconnect import KiteConnect
from src.config import Config

class PortfolioService:
    def __init__(self):
        self.kite = KiteConnect(api_key=Config.KITE_API_KEY)

        if Config.KITE_ACCESS_TOKEN:
            self.kite.set_access_token(Config.KITE_ACCESS_TOKEN)
        else:
            raise ValueError(
                "No KITE_ACCESS_TOKEN found in .env"
                "Please run: python auth/login.py"
            )
        
    def fetch_holdings(self):
        try:
            raw_holdings = self.kite.holdings()

            holdings = []
            for item in raw_holdings:
                holdings.append({
                    "symbol": item["tradingsymbol"],
                    "quantity": item["quantity"],
                    "avg_price": round(item["average_price"], 2),
                    "pnl": round(item["pnl"], 2),
                    "last_price": round(item["last_price"], 2),
                })

            holdings.sort(key=lambda x: x["symbol"])

            print(f"Fetched {len(holdings)} holdings from Zerodha")
            return holdings
            
        except Exception as e:
            print(f"Error fetching holdings: {e}")
            raise

    def get_symbols(self):
        holdings = self.fetch_holdings()
        return [h["symbol"] for h in holdings]