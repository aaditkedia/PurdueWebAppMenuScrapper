"""
Configuration constants for the Purdue menu scraper.
"""
from pathlib import Path

# The 5 dining courts
DINING_COURTS = [
    "Wiley",
    "Earhart",
    "Hillenbrand",
    "Windsor",
    "Ford"
]

# The 5 meal types (used for HTML scraping)
MEAL_TIMES = [
    "Breakfast",
    "Lunch",
    "Late Lunch",
    "Dinner",
    "Brunch"
]

# Paths for debug output
DEBUG_JSON_PATH = Path(r"C:\Users\aadit\Desktop\Purdue\Code\tools\web-scrapers\WescraperMenuScript\debug_json")
DEBUG_HTML_PATH = Path(r"C:\Users\aadit\Desktop\Purdue\Code\tools\web-scrapers\WescraperMenuScript\debug_html")

# The specific nutrition fields we want to capture
NUTRITION_FIELDS = [
    "Serving Size",
    "Calories",
    "Total Fat",
    "Saturated Fat",
    "Trans Fat",
    "Cholesterol",
    "Sodium",
    "Total Carbohydrate",
    "Dietary Fiber",
    "Total Sugars",
    "Protein"
]

# Base URLs
BASE_URL = "https://dining.purdue.edu"
API_BASE_URL = "https://api.hfs.purdue.edu/menus/v2"

# HTTP headers to mimic a real browser
DEFAULT_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
    'Referer': 'https://dining.purdue.edu/'
}

# Request delays (in seconds)
API_REQUEST_DELAY = 0.5
HTML_REQUEST_DELAY = 0.5
ITEM_REQUEST_DELAY = 0.2  # Not used with concurrent fetching

# Performance settings
MAX_CONCURRENT_WORKERS = 5  # Number of concurrent threads for fetching item details (5-10 recommended)
SAVE_DEBUG_JSON = True  # Set to False to skip saving debug JSON files (faster)
