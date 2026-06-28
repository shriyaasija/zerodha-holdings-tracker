from dotenv import load_dotenv
import os

load_dotenv()

class Config: 
    KITE_API_KEY = os.getenv("KITE_API_KEY")
    KITE_API_SECRET = os.getenv("KITE_API_SECRET")
    KITE_ACCESS_TOKEN = os.getenv("KITE_ACCESS_TOKEN")

    EXCEL_FILE_PATH = "portfolio_tracker.xlsx"

    NUM_FRIDAYS = 12