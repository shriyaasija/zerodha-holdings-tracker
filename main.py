import sys
import os
import schedule
import time
import datetime
import threading
from src.portfolio_service import PortfolioService
from src.price_service import PriceService
from src.excel_service import ExcelService

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.gui import FinanceTrackerGUI


def main():
    """
    Application entry point.
    Creates the GUI and starts it.
    """
    print("Starting Zerodha Finance Tracker...")
    app = FinanceTrackerGUI()
    app.run()
    scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
    scheduler_thread.start()
    print("Application closed.")

def friday_auto_refresh():
    """
    Runs the full data refresh.
    Called automatically every Friday at 15:35 IST (after NSE closes at 15:30).
    """
    print(f"\nScheduled Friday refresh starting at {datetime.datetime.now()}")
    
    try:
        portfolio_svc = PortfolioService()
        price_svc = PriceService()
        excel_svc = ExcelService()
        
        holdings = portfolio_svc.fetch_holdings()
        symbols = [h["symbol"] for h in holdings]
        price_data = price_svc.get_all_friday_data(symbols)
        
        weekly_changes = {}
        for symbol in symbols:
            prices = price_data.get(symbol, [])
            if len(prices) >= 2:
                change = price_svc.compute_weekly_changes(prices)
                change["week_label"] = (
                    f"{prices[-2]['date'].isoformat()} → {prices[-1]['date'].isoformat()}"
                )
                weekly_changes[symbol] = change
        
        excel_svc.update_holdings(holdings, price_data=price_data, weekly_changes=weekly_changes)
        
        if price_data:
            keep_dates = [e["date"] for e in next(iter(price_data.values()))]
            excel_svc.prune_old_friday_columns(keep_dates)
        
        print("Scheduled Friday refresh complete.")
        
    except Exception as e:
        print(f"Scheduled refresh failed: {e}")

def run_scheduler():
    # Schedule the job every Friday at 15:35 (24-hour format, IST)
    schedule.every().friday.at("15:35").do(friday_auto_refresh)
    
    print("Scheduler active: will auto-refresh every Friday at 15:35 IST")
    
    while True:
        schedule.run_pending()
        time.sleep(60)

if __name__ == "__main__":
    main()