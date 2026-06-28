import datetime
import time
import pandas as pd
import yfinance as yf
from src.config import Config


class PriceService:

    def __init__(self):
        pass

    def _get_last_n_fridays(self, n=None):
        if n is None:
            n = Config.NUM_FRIDAYS
        fridays = []
        d = datetime.date.today()
        while len(fridays) < n:
            if d.weekday() == 4:
                fridays.append(d)
            d -= datetime.timedelta(days=1)
        fridays.reverse()
        return fridays

    def _to_yahoo_symbol(self, symbol):
        return f"{symbol}.NS"

    def get_friday_closes(self, symbol):
        fridays = self._get_last_n_fridays()
        oldest_friday = fridays[0]
        yahoo_symbol = self._to_yahoo_symbol(symbol)

        start_date = oldest_friday - datetime.timedelta(days=30)
        end_date = datetime.date.today() + datetime.timedelta(days=1)

        try:
            df = yf.download(
                yahoo_symbol,
                start=start_date.isoformat(),
                end=end_date.isoformat(),
                interval="1d",
                progress=False,
                auto_adjust=True,
            )

            if df.empty:
                print(f"No data returned for {yahoo_symbol}.")
                return []

            # FIX: yfinance v0.2+ uses MultiIndex columns even for single tickers.
            # ("Close", "INFY.NS") → "Close"
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = [col[0] for col in df.columns]

            df = df.reset_index()
            df["day_only"] = df["Date"].dt.date

            results = []
            for friday in fridays:
                close_price = self._get_close_on_or_before(df, friday)
                results.append({"date": friday, "close": close_price})

            return results

        except Exception as e:
            print(f"Error fetching yfinance data for {symbol} ({yahoo_symbol}): {e}")
            return []

    def _get_close_on_or_before(self, df, target_date):
        available = df[df["day_only"] <= target_date]
        if available.empty:
            return None
        last_row = available.iloc[-1]
        close_price = last_row["Close"]
        if pd.isna(close_price):
            return None
        return round(float(close_price), 2)

    def compute_weekly_changes(self, friday_prices, held_since=None):
        if len(friday_prices) < 2:
            return self._empty_weekly_change()

        prev_entry = friday_prices[-2]
        curr_entry = friday_prices[-1]
        prev_friday = prev_entry["date"]
        curr_friday = curr_entry["date"]
        prev_close = prev_entry["close"]
        curr_close = curr_entry["close"]
        week_label = self._week_label(prev_friday, curr_friday)

        if held_since is None or held_since > prev_friday:
            return self._empty_weekly_change(week_label=week_label)

        if prev_close is None or curr_close is None or prev_close == 0:
            return self._empty_weekly_change(week_label=week_label)

        net = round(curr_close - prev_close, 2)
        pct = round((net / prev_close) * 100.0, 2)

        return {
            "pct_change": pct,
            "net_change": net,
            "week_label": week_label,
            "eligible": True,
        }

    def _week_label(self, prev_friday, curr_friday):
        return f"{prev_friday.isoformat()} → {curr_friday.isoformat()}"

    def _empty_weekly_change(self, week_label=""):
        return {
            "pct_change": None,
            "net_change": None,
            "week_label": week_label,
            "eligible": False,
        }

    def get_all_friday_data(self, symbols):
        all_data = {}
        total = len(symbols)
        for i, symbol in enumerate(symbols, 1):
            print(f"  [{i}/{total}] Fetching prices via yfinance: {symbol}...")
            all_data[symbol] = self.get_friday_closes(symbol)
            time.sleep(0.2)
        return all_data