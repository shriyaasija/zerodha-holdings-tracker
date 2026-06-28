import datetime
import os
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from src.config import Config


class ExcelService:

    def __init__(self):
        self.file_path = Config.EXCEL_FILE_PATH
        folder = os.path.dirname(self.file_path)
        if folder:
            os.makedirs(folder, exist_ok=True)

    def load_existing_held_since(self):
        if not os.path.exists(self.file_path):
            return {}
        try:
            wb = openpyxl.load_workbook(self.file_path)
            if "Holdings" not in wb.sheetnames:
                return {}
            ws = wb["Holdings"]
            held_since_col = None
            for col in range(1, ws.max_column + 1):
                if ws.cell(row=1, column=col).value == "Held Since":
                    held_since_col = col
                    break
            if held_since_col is None:
                return {}
            result = {}
            for row in range(2, ws.max_row + 1):
                symbol = ws.cell(row=row, column=1).value
                val    = ws.cell(row=row, column=held_since_col).value
                if symbol and val:
                    if isinstance(val, datetime.datetime):
                        result[symbol] = val.date()
                    elif isinstance(val, datetime.date):
                        result[symbol] = val
            return result
        except Exception as e:
            print(f"⚠️  Could not read Held Since dates: {e}")
            return {}

    def write_holdings(self, holdings, price_data, fridays, held_since_map):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Holdings"

        # ── Headers ──────────────────────────────────────────────────────────

        static_headers = [
            "Symbol", "Quantity", "Avg Price (₹)", "P/L (₹)", "Last Price (₹)", "Held Since"
        ]

        # One column per Friday
        price_headers = [f"Price @ {self._fmt_date(f)}" for f in fridays]

        # ONE column per week — header is the date range, value is the % number only
        week_headers = [
            f"{self._fmt_date(fridays[i])} → {self._fmt_date(fridays[i+1])}"
            for i in range(len(fridays) - 1)
        ]

        # Two summary columns
        summary_headers = ["Overall Gain (%)", "Overall Gain (₹)"]

        all_headers = static_headers + price_headers + week_headers + summary_headers

        # ── Styles ────────────────────────────────────────────────────────────

        HEADER_FILL  = PatternFill("solid", fgColor="1B5E20")
        PRICE_FILL   = PatternFill("solid", fgColor="0D47A1")
        WEEK_FILL    = PatternFill("solid", fgColor="4A148C")
        SUMMARY_FILL = PatternFill("solid", fgColor="B71C1C")
        HEADER_FONT  = Font(bold=True, color="FFFFFF", name="Calibri", size=11)
        BODY_FONT    = Font(name="Calibri", size=11)
        GREEN_FILL   = PatternFill("solid", fgColor="C8E6C9")
        RED_FILL     = PatternFill("solid", fgColor="FFCDD2")
        ALT_FILL     = PatternFill("solid", fgColor="F5F5F5")
        NO_FILL      = PatternFill(fill_type=None)
        thin_border  = Border(
            left=Side(style="thin", color="DDDDDD"),
            right=Side(style="thin", color="DDDDDD"),
            top=Side(style="thin", color="DDDDDD"),
            bottom=Side(style="thin", color="DDDDDD"),
        )

        n_static  = len(static_headers)   # 6
        n_price   = len(price_headers)    # 12
        n_weeks   = len(week_headers)     # 11
        n_summary = len(summary_headers)  # 2

        # ── Header row ────────────────────────────────────────────────────────

        for col_idx, header in enumerate(all_headers, start=1):
            cell           = ws.cell(row=1, column=col_idx, value=header)
            cell.font      = HEADER_FONT
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border    = thin_border
            if col_idx <= n_static:
                cell.fill = HEADER_FILL
            elif col_idx <= n_static + n_price:
                cell.fill = PRICE_FILL
            elif col_idx <= n_static + n_price + n_weeks:
                cell.fill = WEEK_FILL
            else:
                cell.fill = SUMMARY_FILL

        ws.row_dimensions[1].height = 40

        # ── Data rows ─────────────────────────────────────────────────────────

        for row_idx, h in enumerate(holdings, start=2):
            symbol     = h["symbol"]
            quantity   = h["quantity"]
            avg_price  = h["avg_price"]
            pnl        = h["pnl"]
            last_price = h["last_price"]
            held_since = held_since_map.get(symbol)
            row_fill   = ALT_FILL if row_idx % 2 == 0 else NO_FILL

            # Static columns A–F
            for col_idx, val in enumerate(
                [symbol, quantity, avg_price, pnl, last_price, held_since], start=1
            ):
                cell           = ws.cell(row=row_idx, column=col_idx, value=val)
                cell.font      = BODY_FONT
                cell.border    = thin_border
                cell.alignment = Alignment(horizontal="center")
                if col_idx == 4 and isinstance(val, (int, float)):
                    cell.fill = GREEN_FILL if val >= 0 else RED_FILL
                else:
                    cell.fill = row_fill

            # Price lookup
            price_by_date = {
                p["date"]: p["close"]
                for p in price_data.get(symbol, [])
            }

            # Friday price columns — N/A before Held Since
            price_col_start = n_static + 1
            for f_idx, friday in enumerate(fridays):
                col_idx        = price_col_start + f_idx
                cell           = ws.cell(row=row_idx, column=col_idx)
                cell.font      = BODY_FONT
                cell.border    = thin_border
                cell.alignment = Alignment(horizontal="right")
                cell.fill      = row_fill
                if held_since is not None and friday < held_since:
                    cell.value = "N/A"
                else:
                    close = price_by_date.get(friday)
                    cell.value = close
                    if close is not None:
                        cell.number_format = "#,##0.00"

            # Weekly % gain — ONE column per week, just the number
            week_col_start = price_col_start + n_price
            for i in range(n_weeks):
                prev_friday = fridays[i]
                curr_friday = fridays[i + 1]
                col_idx     = week_col_start + i   # exactly one column per week

                cell           = ws.cell(row=row_idx, column=col_idx)
                cell.font      = BODY_FONT
                cell.border    = thin_border
                cell.alignment = Alignment(horizontal="right")

                prev_close = price_by_date.get(prev_friday)
                curr_close = price_by_date.get(curr_friday)

                if (
                    held_since is not None
                    and held_since <= prev_friday
                    and prev_close is not None
                    and curr_close is not None
                    and prev_close != 0
                ):
                    pct        = round(((curr_close - prev_close) / prev_close) * 100, 2)
                    cell.value = pct
                    cell.number_format = '0.00"%"'
                    cell.fill  = GREEN_FILL if pct >= 0 else RED_FILL
                else:
                    cell.value = None
                    cell.fill  = row_fill

            # ── Summary columns ───────────────────────────────────────────────
            # start_price = first Friday price on or after Held Since
            # end_price   = last Friday with a valid price

            summary_col_start = week_col_start + n_weeks

            # Overall Gain % from average price
            overall_pct_cell           = ws.cell(row=row_idx, column=summary_col_start)
            overall_pct_cell.font      = BODY_FONT
            overall_pct_cell.border    = thin_border
            overall_pct_cell.alignment = Alignment(horizontal="right")

            if avg_price is not None and avg_price != 0 and last_price is not None:
                overall_pct = round(((last_price - avg_price) / avg_price) * 100, 2)
                overall_pct_cell.value         = overall_pct
                overall_pct_cell.number_format = '0.00"%"'
                overall_pct_cell.fill          = GREEN_FILL if overall_pct >= 0 else RED_FILL
            else:
                overall_pct_cell.value = None
                overall_pct_cell.fill  = row_fill

            # Overall Gain ₹ from average price
            overall_inr_cell           = ws.cell(row=row_idx, column=summary_col_start + 1)
            overall_inr_cell.font      = BODY_FONT
            overall_inr_cell.border    = thin_border
            overall_inr_cell.alignment = Alignment(horizontal="right")

            if avg_price is not None and last_price is not None and quantity is not None:
                overall_inr = round((last_price - avg_price) * quantity, 2)
                overall_inr_cell.value         = overall_inr
                overall_inr_cell.number_format = '#,##0.00'
                overall_inr_cell.fill          = GREEN_FILL if overall_inr >= 0 else RED_FILL
            else:
                overall_inr_cell.value = None
                overall_inr_cell.fill  = row_fill

        # ── Column widths ─────────────────────────────────────────────────────

        for i, w in enumerate([14, 10, 14, 14, 14, 12], start=1):
            ws.column_dimensions[get_column_letter(i)].width = w

        for i in range(n_price):
            ws.column_dimensions[get_column_letter(n_static + 1 + i)].width = 16

        for i in range(n_weeks):
            ws.column_dimensions[get_column_letter(n_static + n_price + 1 + i)].width = 20

        for i in range(n_summary):
            ws.column_dimensions[
                get_column_letter(n_static + n_price + n_weeks + 1 + i)
            ].width = 18

        ws.freeze_panes = "B2"
        wb.save(self.file_path)
        print(f"✅ Excel saved: {self.file_path}")

    def _fmt_date(self, d):
        if os.name == "nt":
            return d.strftime("%#d %b %Y")
        return d.strftime("%-d %b %Y")