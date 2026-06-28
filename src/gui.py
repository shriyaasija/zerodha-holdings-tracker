import PySimpleGUI as sg
import threading
import datetime
from src.portfolio_service import PortfolioService
from src.price_service import PriceService
from src.excel_service import ExcelService
from src.config import Config


class FinanceTrackerGUI:
    def __init__(self):
        # Color theme
        sg.theme("LightGreen3")
        
        # --- Layout ---
        # A PySimpleGUI layout is a list of rows.
        # Each row is a list of elements.
        # sg.Text = a text label
        # sg.Button = a clickable button
        # sg.Multiline = a scrollable text box (for logs)
        
        self.layout = [
            # Title bar
            [sg.Text("📈 Zerodha Finance Tracker", 
                     font=("Helvetica", 16, "bold"), 
                     text_color="#1F6B43")],
            
            [sg.HSeparator()],  # horizontal divider line
            
            # Status bar
            [sg.Text("Status:"), 
             sg.Text("Idle — ready to refresh.", 
                     key="-STATUS-", 
                     size=(50, 1),
                     text_color="gray")],
            
            [sg.HSeparator()],
            
            # Action buttons
            [
                sg.Button("🔄 Refresh Holdings Only", 
                          key="-REFRESH-HOLDINGS-",
                          tooltip="Fetch your current holdings from Zerodha and update Excel.\n"
                                  "Does NOT update price history."),
                
                sg.Button("📊 Full Refresh (Holdings + Prices)", 
                          key="-FULL-REFRESH-",
                          button_color=("#FFFFFF", "#1F6B43"),
                          tooltip="Fetch holdings AND all 12 Friday prices.\nThis takes 1-2 minutes."),
            ],
            
            [sg.HSeparator()],
            
            # Log area — shows what's happening behind the scenes
            [sg.Text("Log:", font=("Helvetica", 10, "bold"))],
            [sg.Multiline(
                key="-LOG-",
                size=(70, 15),
                autoscroll=True,          # auto-scroll to bottom
                disabled=True,            # read-only
                background_color="#F9F9F9",
                text_color="#333333",
                font=("Courier", 9)
            )],
            
            [sg.HSeparator()],
            
            # Footer
            [
                sg.Text(f"Excel file: {Config.EXCEL_FILE_PATH}", 
                        text_color="gray", 
                        font=("Helvetica", 8)),
                sg.Push(),  # pushes next element to the right
                sg.Button("Exit", key="-EXIT-"),
            ]
        ]
        
        # Create the window
        self.window = sg.Window(
            "Zerodha Finance Tracker",
            self.layout,
            size=(700, 550),
            finalize=True  # needed for thread-safe window updates
        )
        
        # Track whether a background task is running
        # (prevents starting two refreshes at once)
        self.is_running = False
    
    # -------------------------------------------------------------------------
    # LOGGING HELPER
    # -------------------------------------------------------------------------
    
    def _log(self, message):
        """
        Appends a timestamped message to the log text box.
        Thread-safe: can be called from background threads.
        """
        import datetime
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.window["-LOG-"].print(f"[{timestamp}] {message}")
    
    def _set_status(self, message, color="gray"):
        """Updates the status bar text."""
        self.window["-STATUS-"].update(message, text_color=color)
    
    # -------------------------------------------------------------------------
    # BACKGROUND TASK RUNNER
    # -------------------------------------------------------------------------
    
    def _run_in_background(self, task_func, task_name):
        """
        Runs a function in a background thread.
        
        Why threading?
        When Python runs code, it normally does one thing at a time.
        If we call fetch_holdings() in the main thread, the GUI freezes
        until the API responds. Threading lets us run the API call
        in a parallel "thread" while the main thread keeps the GUI alive.
        
        Args:
            task_func: the function to run (e.g., self._do_full_refresh)
            task_name: a human-readable name for logging
        """
        if self.is_running:
            sg.popup_error("A refresh is already running. Please wait.", title="Busy")
            return
        
        self.is_running = True
        self._set_status(f"⏳ {task_name} in progress...", color="orange")
        self._log(f"Started: {task_name}")
        
        # threading.Thread creates a new thread
        # target=task_func tells it which function to run
        # daemon=True means the thread dies when the main program closes
        thread = threading.Thread(target=task_func, daemon=True)
        thread.start()
    
    # -------------------------------------------------------------------------
    # REFRESH ACTIONS
    # -------------------------------------------------------------------------
    
    def _do_holdings_refresh(self):
        """
        Background task: fetches holdings from Zerodha and updates Excel
        WITHOUT fetching price history.
        
        Good for: quickly syncing after a trade during market hours.
        """
        try:
            self._log("Connecting to Zerodha...")
            portfolio_svc = PortfolioService()
            
            self._log("Fetching holdings...")
            holdings = portfolio_svc.fetch_holdings()
            
            self._log(f"Got {len(holdings)} holdings. Updating Excel...")
            excel_svc = ExcelService()
            excel_svc.update_holdings(holdings)
            
            self._log(f"Done! {len(holdings)} stocks written to Excel.")
            self._set_status(f"✅ Holdings updated — {len(holdings)} stocks.", color="green")
            
        except Exception as e:
            error_msg = str(e)
            self._log(f"ERROR: {error_msg}")
            self._set_status(f"Error: {error_msg[:60]}", color="red")
            
        finally:
            # This always runs — even if there was an error
            self.is_running = False
    
    def _do_full_refresh(self):
        # 1. Fetch holdings from Kite
        portfolio_svc = PortfolioService()
        holdings = portfolio_svc.fetch_holdings()
        symbols = [h["symbol"] for h in holdings]

        # 2. Load existing held_since dates (so we don't reset them)
        excel_svc = ExcelService()
        held_since_map = excel_svc.load_existing_held_since()

        # 3. Any symbol not yet in the map → set held_since = today
        today = datetime.date.today()
        for symbol in symbols:
            held_since_map.setdefault(symbol, today)

        # 4. Fetch Friday price data from yfinance
        price_svc = PriceService()
        fridays = price_svc._get_last_n_fridays()
        price_data = price_svc.get_all_friday_data(symbols)

        # 5. Write everything to Excel
        excel_svc.write_holdings(
            holdings=holdings,
            price_data=price_data,
            fridays=fridays,
            held_since_map=held_since_map,
        )
    
    # -------------------------------------------------------------------------
    # MAIN EVENT LOOP
    # -------------------------------------------------------------------------
    
    def run(self):
        """
        Starts the GUI event loop.
        
        A GUI event loop is like: "keep the window open and watch for button clicks."
        Every time a button is clicked, PySimpleGUI tells us the button's key.
        We check which key it was and call the appropriate action.
        """
        self._log("Application started. Ready for commands.")
        
        while True:
            # window.read() blocks until a button is clicked or the window is closed
            # event = the key of the element that was clicked (e.g., "-FULL-REFRESH-")
            # values = current values of all input fields (not needed here)
            event, values = self.window.read(timeout=100)  # timeout=100ms
            
            # Window closed or Exit button clicked
            if event in (sg.WINDOW_CLOSED, "-EXIT-"):
                self._log("Closing application.")
                break
            
            # Refresh Holdings Only button
            if event == "-REFRESH-HOLDINGS-":
                self._run_in_background(
                    self._do_holdings_refresh, 
                    "Holdings Refresh"
                )
            
            # Full Refresh button
            if event == "-FULL-REFRESH-":
                self._run_in_background(
                    self._do_full_refresh, 
                    "Full Refresh"
                )
        
        self.window.close()