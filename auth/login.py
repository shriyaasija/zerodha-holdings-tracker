import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kiteconnect import KiteConnect
from src.config import Config
from dotenv import set_key
import os

def authenticate():
    kite = KiteConnect(api_key=Config.KITE_API_KEY)

    login_url = kite.login_url()
    print("\n=== ZERODHA LOGIN ===")
    print("Open this URL in your browser and log in:")
    print(f"\n{login_url}\n")
    print("After logging in, your browser will be redirected to a URL like:")
    print("https://127.0.0.1?request_token=XXXXXXXXXXXXXXXX&action=login&status=success")
    print("\nCopy the value after 'request_token=' from your browser's address bar.")

    request_token = input("\nPaste request token here: ").strip()

    try: 
        data = kite.generate_session(request_token, api_secret=Config.KITE_API_SECRET)
        access_token = data["access_token"]

        env_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            ".env"
        )
        set_key(env_path, "KITE_ACCESS_TOKEN", access_token)

        print(f"\nAuthentication successful!")
        print(f"Access token saved to .env")
        print(f"Now run: python main.py\n")

        return access_token

    except Exception as e:
        print(f"\nAuthentication failed: {e}")
        return None

if __name__ == '__main__':
    authenticate()