"""
Scraping functions for fetching menu data from API and HTML pages.
"""
import requests
import json
import time
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from .config import (
    DINING_COURTS, MEAL_TIMES, DEBUG_JSON_PATH, DEBUG_HTML_PATH,
    BASE_URL, API_BASE_URL, DEFAULT_HEADERS,
    API_REQUEST_DELAY, HTML_REQUEST_DELAY, ITEM_REQUEST_DELAY,
    NUTRITION_FIELDS
)
from .parsers import parse_item_nutrition, parse_item_page_html, extract_meal_name_from_page, extract_station_name_from_context

# Cache for item details to avoid re-fetching same items across courts/meals
_item_cache = {}


def extract_item_id_from_href(href):
    """
    Extracts the item UUID from links like '/menus/item/<item_id>'.
    """
    if not href:
        return None
    parts = href.strip().split("/")
    return parts[-1] if parts else None


def fetch_item_details_api(item_id, headers, use_cache=True, verbose=False):
    """
    Fetch item details (including Nutrition) via the API using the item UUID.
    Uses caching to avoid re-fetching the same item multiple times.
    """
    # Check cache first
    if use_cache and item_id in _item_cache:
        return _item_cache[item_id]
    
    item_url = f"{API_BASE_URL}/items/{item_id}"
    resp = requests.get(item_url, headers=headers, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    
    # Cache the result
    if use_cache:
        _item_cache[item_id] = data
    
    return data


def scrape_site_api(scrape_date, max_workers=5, save_debug_json=True):
    """
    Optimized function to scrape the dining API with concurrent requests.
    
    Args:
        scrape_date: Date to scrape
        max_workers: Number of concurrent threads for fetching item details (default: 5)
        save_debug_json: Whether to save debug JSON files (default: True)
    """
    # Create the debug directory if needed
    if save_debug_json:
        DEBUG_JSON_PATH.mkdir(parents=True, exist_ok=True)

    # Get the date components for the URL (e.g., "2025-11-13")
    date_string = scrape_date.strftime("%Y-%m-%d")

    # Clear cache for new scrape session
    _item_cache.clear()
    
    all_food_items = []
    
    print(f"--- Starting optimized API scrape for {date_string} ---")
    
    # Iterate through Courts
    for idx, court in enumerate(DINING_COURTS, 1):
        api_url = f"{API_BASE_URL}/locations/{court}/{date_string}"
        
        print(f"\n{'='*60}")
        
        print(f"Scraping API for all meals at: {court}")
        
        try:
            # Fetch the menu data from the API
            time.sleep(API_REQUEST_DELAY)
            response = requests.get(api_url, headers=DEFAULT_HEADERS, timeout=15) 
            response.raise_for_status()
            
            # Load the response text as a JSON object
            data = response.json()
            
            # Save JSON for debugging (optional)
            if save_debug_json:
                json_filename = f"API_{court}_ALL_MEALS.json"
                json_save_path = DEBUG_JSON_PATH / json_filename
                with open(json_save_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2)

            # Check if the "Meals" key exists and has data
            meals_list = data.get('Meals', [])
            if not meals_list:
                continue

            # Phase 1: Collect all items that need nutrition data fetching
            items_to_fetch = []  # List of (item_id, food_name, court, meal_name)
            items_without_nutrition = []  # Items without NutritionReady
            
            for meal_data in meals_list:
                meal_name = meal_data.get('Name', 'Unknown Meal')
                stations_list = meal_data.get('Stations', [])
                
                for station in stations_list:
                    station_name = station.get('Name', 'Unknown Station')
                    items_list = station.get('Items', [])
                    
                    for item in items_list:
                        food_name = item.get('Name', 'Unknown Food')
                        item_id = item.get('ID')
                        nutrition_ready = item.get('NutritionReady', False)
                        
                        if nutrition_ready and item_id:
                            # Will fetch concurrently
                            items_to_fetch.append((item_id, food_name, court, meal_name, station_name))
                        else:
                            # Store items without nutrition for later
                            nutrition_data = {field: "N/A" for field in NUTRITION_FIELDS}
                            nutrition_data['Calories_Value'] = None
                            # Try parsing from item if it has Nutrition
                            if item.get('Nutrition'):
                                nutrition_data = parse_item_nutrition(item)
                            nutrition_data['Name'] = food_name
                            nutrition_data['Court'] = court.capitalize()
                            nutrition_data['Meal'] = meal_name
                            nutrition_data['Station'] = station_name
                            nutrition_data['Item_ID'] = item_id  # Store item ID
                            nutrition_data['IsVegetarian'] = item.get('IsVegetarian', False)
                            nutrition_data['NutritionReady'] = nutrition_ready
                            items_without_nutrition.append(nutrition_data)
            
            
            # Phase 2: Fetch items concurrently
            def fetch_and_parse_item(args):
                item_id, food_name, court_name, meal_name, station_name = args
                try:
                    item_details = fetch_item_details_api(item_id, DEFAULT_HEADERS, use_cache=True, verbose=False)
                    detailed_item = item_details.get('Item', item_details)
                    nutrition_data = parse_item_nutrition(detailed_item)
                    nutrition_data['Name'] = food_name
                    nutrition_data['Court'] = court_name.capitalize()
                    nutrition_data['Meal'] = meal_name
                    nutrition_data['Station'] = station_name
                    nutrition_data['Item_ID'] = item_id  # Store item ID for database
                    nutrition_data['IsVegetarian'] = detailed_item.get('IsVegetarian', False)
                    nutrition_data['NutritionReady'] = True
                    return nutrition_data, None
                except Exception as e:
                    # Return default on error
                    nutrition_data = {field: "N/A" for field in NUTRITION_FIELDS}
                    nutrition_data['Calories_Value'] = None
                    nutrition_data['Name'] = food_name
                    nutrition_data['Court'] = court_name.capitalize()
                    nutrition_data['Meal'] = meal_name
                    nutrition_data['Station'] = station_name
                    nutrition_data['Item_ID'] = item_id  # Store item ID even on error
                    nutrition_data['IsVegetarian'] = False
                    nutrition_data['NutritionReady'] = False
                    return nutrition_data, str(e)
            
            # Fetch items concurrently
            fetched_items = []
            failed_count = 0
            
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                future_to_item = {
                    executor.submit(fetch_and_parse_item, item_args): item_args 
                    for item_args in items_to_fetch
                }
                
                completed = 0
                for future in as_completed(future_to_item):
                    completed += 1
                    nutrition_data, error = future.result()
                    fetched_items.append(nutrition_data)
                    if error:
                        failed_count += 1
            
            # Combine all items
            all_food_items.extend(fetched_items)
            all_food_items.extend(items_without_nutrition)
            
                
        except requests.exceptions.HTTPError as e:
            status_code = e.response.status_code
            print(f"  Menu not found or server error ({status_code}). Skipping {court}.")
        except requests.exceptions.RequestException as e:
            print(f"  [!] Failed to fetch API (Network error): {e}")
        except json.JSONDecodeError as e:
            print(f"  [!] Failed to parse JSON response: {e}")
        except Exception as e:
            import traceback
            print(f"  [!] Unexpected error: {e}")
    
    print(f"\n{'='*60}")
    print(f"{'='*60}\n")
                    
    return all_food_items


def scrape_site_html(scrape_date):
    """
    Scrapes menu data from HTML pages by finding item links and following them.
    Based on the actual HTML structure: finds links with class 'station-item'.
    """
    # Create the debug directory if it doesn't exist
    DEBUG_HTML_PATH.mkdir(parents=True, exist_ok=True)
    
    # Get date components for URL: dining.purdue.edu/menus/{court}/{year}/{month}/{day}/
    year = scrape_date.year
    month = scrape_date.month
    day = scrape_date.day
    
    all_food_items = []
    
    print(f"--- Starting HTML scrape for {year}/{month}/{day} ---")
    
    request_count = 0
    total_requests = len(DINING_COURTS) * len(MEAL_TIMES)
    
    for court_idx, court in enumerate(DINING_COURTS, 1):
        print(f"\n{'='*60}")
        
        for meal_idx, meal in enumerate(MEAL_TIMES, 1):
            request_count += 1
            
            # Construct the HTML page URL
            # Format: https://dining.purdue.edu/menus/{court}/{year}/{month}/{day}/
            html_url = f"{BASE_URL}/menus/{court}/{year}/{month}/{day}/"
            
            print(f"  Attempting to scrape HTML: {html_url}")
            
            try:
                time.sleep(HTML_REQUEST_DELAY)
                response = requests.get(html_url, headers=DEFAULT_HEADERS)
                response.raise_for_status()
                
                # Save HTML for debugging
                html_filename = f"MENU_{court}_{meal}.html"
                html_save_path = DEBUG_HTML_PATH / html_filename
                with open(html_save_path, 'w', encoding='utf-8') as f:
                    f.write(response.text)
                
                # Parse HTML with BeautifulSoup
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Extract meal name from the page (may show multiple meals, so we'll try to determine per-item)
                page_meal_name = extract_meal_name_from_page(soup)
                
                # Try the meal from the loop first, but we'll override if we find meal-specific sections
                current_meal_name = meal if page_meal_name == "Unknown Meal" else page_meal_name
                
                # Find all menu item links using the structure from the screenshot
                # Links are in: <a class="station-item" href="/menus/item/<uuid>">
                menu_links = soup.select("a.station-item[href*='/menus/item/']")
                
                if not menu_links:
                    # Try alternative selector - any anchor with href containing /menus/item/
                    menu_links = soup.find_all('a', href=re.compile(r'/menus/item/'))
                
                if menu_links:
                    # Try to group items by meal sections if the page shows multiple meals
                    # Look for meal-specific containers or headings
                    meal_sections = {}
                    for meal_time in MEAL_TIMES:
                        # Try to find sections that contain meal names
                        meal_heading = soup.find(string=re.compile(meal_time, re.IGNORECASE))
                        if meal_heading:
                            # Find the parent container
                            parent = meal_heading.parent
                            for _ in range(3):
                                if parent:
                                    parent_class = parent.get('class', [])
                                    if any('meal' in str(c).lower() or 'section' in str(c).lower() for c in parent_class):
                                        meal_sections[meal_time] = parent
                                        break
                                    parent = parent.parent
                    
                    items_added_before = len(all_food_items)
                    
                    for html_item_idx, anchor in enumerate(menu_links, 1):
                        # Determine which meal this item belongs to
                        item_meal_name = current_meal_name
                        
                        # Check if this anchor is within a specific meal section
                        for meal_time, meal_container in meal_sections.items():
                            if meal_container and anchor in meal_container.descendants:
                                item_meal_name = meal_time
                                break
                        href = anchor.get("href", "").strip()
                        item_id = extract_item_id_from_href(href)
                        detail_url = urljoin(BASE_URL, href)
                        
                        # Extract item name from the anchor tag
                        item_label = anchor.get_text(" ", strip=True)
                        if not item_label or item_label == "":
                            text_elem = anchor.find(string=True, recursive=True)
                            if text_elem:
                                item_label = str(text_elem).strip()
                        item_label = item_label or "Unknown Food"
                        
                        nutrition_data = {field: "N/A" for field in NUTRITION_FIELDS}
                        nutrition_data["Calories_Value"] = None
                        fetch_success = False
                        
                        # First try the item API if we have an ID
                        if item_id:
                            try:
                                item_payload = fetch_item_details_api(item_id, DEFAULT_HEADERS)
                                payload = item_payload.get("Item", item_payload)
                                nutrition_data = parse_item_nutrition(payload)
                                fetch_success = True
                            except Exception as e:
                                pass
                        
                        # Fallback: fetch the item HTML page and parse
                        if not fetch_success:
                            try:
                                time.sleep(ITEM_REQUEST_DELAY)
                                resp_item = requests.get(detail_url, headers=DEFAULT_HEADERS)
                                resp_item.raise_for_status()
                                nutrition_data = parse_item_page_html(resp_item.text)
                                fetch_success = True
                            except Exception as e:
                                pass
                        
                        # Set metadata and append
                        nutrition_data["Name"] = item_label
                        nutrition_data["Court"] = court.capitalize()
                        nutrition_data["Meal"] = item_meal_name
                        all_food_items.append(nutrition_data)
                    
                    items_added = len(all_food_items) - items_added_before
                
                # Also try to find embedded JSON data as a fallback
                script_tags = soup.find_all('script')
                for script in script_tags:
                    script_text = script.string
                    if script_text:
                        json_match = re.search(r'window\.__[A-Z_]+__\s*=\s*({.+?});', script_text, re.DOTALL)
                        if json_match:
                            try:
                                embedded_data = json.loads(json_match.group(1))
                                if 'Meals' in embedded_data or ('menu' in embedded_data and 'Meals' in embedded_data['menu']):
                                    pass  # Could parse this here if needed
                            except json.JSONDecodeError:
                                pass
                
            except requests.exceptions.HTTPError as e:
                status_code = e.response.status_code
                print(f"  Menu not found or server error ({status_code}). Skipping {court} - {meal}.")
            except requests.exceptions.RequestException as e:
                print(f"  [!] Failed to fetch HTML (Network error): {e}")
            except Exception as e:
                import traceback
                print(f"  [!] Error parsing HTML: {e}")
    
    print(f"\n{'='*60}")
    print(f"{'='*60}\n")
    
    return all_food_items
