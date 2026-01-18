"""
Flask API backend for Purdue Menu Scraper Web App.
"""
from flask import Flask, jsonify, request, render_template
from flask_cors import CORS
from datetime import date, datetime
import time
import math
import socket
import sys
import signal
import os
import threading

from core.config import DINING_COURTS, MAX_CONCURRENT_WORKERS, SAVE_DEBUG_JSON
from core.scrapers import scrape_site_api
from core.utils import (
    filter_nutrition_data,
    sort_data_by_calories,
    sort_data_by_real_food_calories,
    sort_data_by_protein_fat_ratio,
    group_data_by_meal,
    calculate_protein_fat_ratio
)

app = Flask(__name__)
CORS(app)  # Allow frontend to access API

# Cache for menu data (cache for 5 minutes to reduce API calls)
_menu_cache = {}
_cache_timestamps = {}
CACHE_DURATION = 300  # 5 minutes in seconds


def sanitize_for_json(obj):
    """
    Recursively sanitize data structure to remove float('inf') values
    which can't be serialized to JSON. Converts inf to None.
    """
    if isinstance(obj, dict):
        return {key: sanitize_for_json(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [sanitize_for_json(item) for item in obj]
    elif isinstance(obj, float) and (math.isinf(obj) or math.isnan(obj)):
        return None
    else:
        return obj


def get_cached_data(scrape_date_str):
    """Get cached menu data if it's still fresh."""
    if scrape_date_str in _menu_cache:
        timestamp = _cache_timestamps.get(scrape_date_str, 0)
        if time.time() - timestamp < CACHE_DURATION:
            return _menu_cache[scrape_date_str]
    return None


def set_cached_data(scrape_date_str, data):
    """Cache menu data with timestamp."""
    _menu_cache[scrape_date_str] = data
    _cache_timestamps[scrape_date_str] = time.time()


@app.route('/')
def index():
    """Serve the main HTML page."""
    return render_template('index.html')


@app.route('/api/menu', methods=['GET'])
def get_menu():
    """
    Get menu data for a specific date.
    Query parameters:
    - date: YYYY-MM-DD format (optional, defaults to today)
    - meal: Filter by meal type (optional)
    - court: Filter by dining court (optional)
    - sort: 'calories', 'real_food', or 'protein_fat_ratio' (optional)
    """
    try:
        # Get date parameter or use today
        date_str = request.args.get('date')
        if date_str:
            try:
                scrape_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                return jsonify({'error': 'Invalid date format. Use YYYY-MM-DD'}), 400
        else:
            scrape_date = date.today()
        
        date_str_key = scrape_date.isoformat()
        
        # Check cache first
        cached_data = get_cached_data(date_str_key)
        if cached_data:
            all_data = cached_data
        else:
            # Scrape the data
            all_data = scrape_site_api(
                scrape_date,
                max_workers=MAX_CONCURRENT_WORKERS,
                save_debug_json=SAVE_DEBUG_JSON
            )
            
            if not all_data:
                return jsonify({'error': 'No menu data found for this date'}), 404
            
            # Filter the data
            all_data = filter_nutrition_data(
                all_data,
                remove_all_na=True,
                remove_zero_calories=True,
                remove_fruits_vegetables=True
            )
            
            # Cache the filtered data
            set_cached_data(date_str_key, all_data)
        
        # Apply filters
        filtered_data = all_data.copy()
        
        # Filter by meal
        meal_filter = request.args.get('meal')
        if meal_filter:
            filtered_data = [item for item in filtered_data 
                           if item.get('Meal', '').lower() == meal_filter.lower()]
        
        # Filter by court
        court_filter = request.args.get('court')
        if court_filter:
            filtered_data = [item for item in filtered_data 
                           if item.get('Court', '').lower() == court_filter.lower()]
        
        # Apply sorting
        sort_type = request.args.get('sort', 'calories')
        if sort_type == 'real_food':
            filtered_data = sort_data_by_real_food_calories(filtered_data)
        elif sort_type == 'protein_fat_ratio':
            filtered_data = sort_data_by_protein_fat_ratio(filtered_data)
        else:
            filtered_data = sort_data_by_calories(filtered_data)
        
        # Add protein-to-fat ratio to each item
        # Note: Convert float('inf') to None for JSON compatibility
        for item in filtered_data:
            ratio = calculate_protein_fat_ratio(item)
            if ratio is not None:
                if ratio == float('inf'):
                    item['Protein_Fat_Ratio'] = '∞'
                    item['Protein_Fat_Ratio_Value'] = None  # Use None instead of inf for JSON
                    item['Protein_Fat_Ratio_IsInfinite'] = True  # Flag to indicate infinite ratio
                else:
                    item['Protein_Fat_Ratio'] = f"{ratio:.2f}"
                    item['Protein_Fat_Ratio_Value'] = ratio
                    item['Protein_Fat_Ratio_IsInfinite'] = False
            else:
                item['Protein_Fat_Ratio'] = 'N/A'
                item['Protein_Fat_Ratio_Value'] = None
                item['Protein_Fat_Ratio_IsInfinite'] = False
        
        # Sanitize data to remove any inf/nan values before JSON serialization
        sanitized_data = sanitize_for_json(filtered_data)
        
        return jsonify({
            'success': True,
            'date': date_str_key,
            'count': len(filtered_data),
            'data': sanitized_data
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/menu/meals', methods=['GET'])
def get_meals():
    """Get all available meals for a specific date."""
    try:
        date_str = request.args.get('date')
        if date_str:
            try:
                scrape_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                return jsonify({'error': 'Invalid date format'}), 400
        else:
            scrape_date = date.today()
        
        date_str_key = scrape_date.isoformat()
        
        # Get cached or scrape data
        cached_data = get_cached_data(date_str_key)
        if cached_data:
            all_data = cached_data
        else:
            all_data = scrape_site_api(
                scrape_date,
                max_workers=MAX_CONCURRENT_WORKERS,
                save_debug_json=SAVE_DEBUG_JSON
            )
            if all_data:
                all_data = filter_nutrition_data(
                    all_data,
                    remove_all_na=True,
                    remove_zero_calories=True,
                    remove_fruits_vegetables=True
                )
                set_cached_data(date_str_key, all_data)
        
        if not all_data:
            return jsonify({'error': 'No menu data found'}), 404
        
        # Group by meal
        meals_data = group_data_by_meal(all_data)
        
        # Get counts and courts for each meal
        meal_info = {}
        for meal_name, items in meals_data.items():
            courts = list(set(item.get('Court', 'Unknown') for item in items))
            meal_info[meal_name] = {
                'count': len(items),
                'courts': sorted(courts)
            }
        
        return jsonify({
            'success': True,
            'meals': meal_info
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/menu/stats', methods=['GET'])
def get_stats():
    """Get statistics about menu data."""
    try:
        date_str = request.args.get('date')
        if date_str:
            try:
                scrape_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                return jsonify({'error': 'Invalid date format'}), 400
        else:
            scrape_date = date.today()
        
        date_str_key = scrape_date.isoformat()
        
        # Get cached or scrape data
        cached_data = get_cached_data(date_str_key)
        if cached_data:
            all_data = cached_data
        else:
            all_data = scrape_site_api(
                scrape_date,
                max_workers=MAX_CONCURRENT_WORKERS,
                save_debug_json=SAVE_DEBUG_JSON
            )
            if all_data:
                all_data = filter_nutrition_data(
                    all_data,
                    remove_all_na=True,
                    remove_zero_calories=True,
                    remove_fruits_vegetables=True
                )
                set_cached_data(date_str_key, all_data)
        
        if not all_data:
            return jsonify({'error': 'No menu data found'}), 404
        
        # Calculate statistics
        stats = {
            'total_items': len(all_data),
            'by_meal': {},
            'by_court': {},
            'avg_calories': 0,
            'items_with_calories': 0
        }
        
        # Group by meal and court
        meals_data = group_data_by_meal(all_data)
        for meal_name, items in meals_data.items():
            stats['by_meal'][meal_name] = len(items)
        
        for item in all_data:
            court = item.get('Court', 'Unknown')
            stats['by_court'][court] = stats['by_court'].get(court, 0) + 1
            
            calories_val = item.get('Calories_Value')
            if calories_val is not None:
                stats['avg_calories'] += calories_val
                stats['items_with_calories'] += 1
        
        if stats['items_with_calories'] > 0:
            stats['avg_calories'] = round(stats['avg_calories'] / stats['items_with_calories'], 2)
        else:
            stats['avg_calories'] = 0
        
        return jsonify({
            'success': True,
            'stats': stats
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def check_port_available(host, port):
    """Check if a port is available."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # Set SO_REUSEADDR to allow port reuse
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((host, port))
        sock.close()
        return True
    except (OSError, socket.error):
        return False
    finally:
        try:
            sock.close()
        except:
            pass


def find_port_process(port):
    """Try to find the process using the port (Windows-specific helper)."""
    try:
        import subprocess
        result = subprocess.run(
            ['netstat', '-ano'],
            capture_output=True,
            text=True,
            timeout=2
        )
        for line in result.stdout.split('\n'):
            if f':{port}' in line and 'LISTENING' in line:
                parts = line.split()
                if len(parts) >= 5:
                    return parts[-1]  # Return PID
    except Exception:
        pass
    return None


# Global server instance for clean shutdown (will be initialized in main)
_server_instance = None
_shutdown_flag = threading.Event()


def signal_handler(sig, frame):
    """Handle shutdown signals gracefully."""
    global _server_instance, _shutdown_flag
    print("\n\n--- Shutting down server... ---")
    # Set flag to break out of main loop
    _shutdown_flag.set()
    
    if _server_instance:
        # Shutdown must be called from a different thread than serve_forever
        # Start shutdown in a new thread to avoid deadlock
        def shutdown_thread():
            try:
                _server_instance.shutdown()
            except Exception as e:
                print(f"Warning during shutdown: {e}")
            try:
                _server_instance.server_close()
            except Exception:
                pass
        
        shutdown_t = threading.Thread(target=shutdown_thread, daemon=True)
        shutdown_t.start()
        shutdown_t.join(timeout=2.0)  # Wait max 2 seconds for shutdown
    
    # Force exit on Windows to ensure port is released immediately
    os._exit(0)


if __name__ == '__main__':
    port = 5000
    host = '0.0.0.0'
    
    # Check if port is available
    if not check_port_available(host, port):
        pid = find_port_process(port)
        print("\n" + "="*70)
        print("  ⚠️  ERROR: Port 5000 is already in use!")
        print("="*70)
        print(f"  The server cannot start because port {port} is already being used.")
        print(f"\n  Solutions:")
        print(f"    1. Wait 10-30 seconds for the port to be released automatically")
        print(f"    2. Close any other terminal windows running this app")
        if pid:
            print(f"    3. Kill the process using: taskkill /PID {pid} /F")
        else:
            print(f"    3. Find and kill the process: netstat -ano | findstr :{port}")
            print(f"       Then kill it: taskkill /PID <PID> /F")
        print("="*70 + "\n")
        sys.exit(1)
    
    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    print("\n" + "="*70)
    print("  🍽️  Purdue Dining Hall Menu Web App")
    print("="*70)
    print(f"  Web App URL: http://localhost:{port}")
    print(f"  Alternative: http://127.0.0.1:{port}")
    print(f"  Press Ctrl+C to stop the server")
    print("="*70 + "\n")
    
    # Use Werkzeug's development server directly for better control
    from werkzeug.serving import make_server
    
    # Monkey-patch socket to use SO_REUSEADDR by default
    # This helps Windows release the port faster
    original_socket = socket.socket
    
    def socket_with_reuse(*args, **kwargs):
        sock = original_socket(*args, **kwargs)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        except (OSError, socket.error):
            pass  # Ignore if option can't be set
        return sock
    
    socket.socket = socket_with_reuse
    
    print("  Starting server...\n")
    
    # Create server instance for clean shutdown
    _server_instance = make_server(
        host,
        port,
        app,
        threaded=True,
        processes=1
    )
    
    # Run server in a separate thread so main thread can handle shutdown
    import threading
    server_thread = threading.Thread(target=_server_instance.serve_forever, daemon=True)
    server_thread.start()
    
    try:
        # Keep main thread alive and wait for interrupt
        # Use time.sleep() instead of blocking join() to allow Ctrl+C to work on Windows
        while server_thread.is_alive() and not _shutdown_flag.is_set():
            time.sleep(0.1)  # Sleep briefly to allow KeyboardInterrupt to be caught
    except KeyboardInterrupt:
        print("\n--- Shutting down server... ---")
        _shutdown_flag.set()
    except SystemExit:
        print("\n--- Shutting down server... ---")
        _shutdown_flag.set()
    except Exception as e:
        print(f"\n--- Server error: {e} ---")
        _shutdown_flag.set()
    finally:
        # Shutdown must be called from a different thread than serve_forever
        if _shutdown_flag.is_set():
            try:
                if _server_instance:
                    _server_instance.shutdown()
            except Exception as e:
                print(f"Warning during shutdown: {e}")
            try:
                if _server_instance:
                    _server_instance.server_close()
            except Exception:
                pass
            print("--- Server stopped cleanly ---\n")
        # Force exit on Windows to release port immediately
        os._exit(0)