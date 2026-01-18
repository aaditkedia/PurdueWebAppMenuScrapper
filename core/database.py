"""
Database module for storing and managing Purdue menu items with nutrition data.
Uses SQLite for persistent storage with automatic updates for changed values.
"""
import sqlite3
import json
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Any

from .config import NUTRITION_FIELDS


DB_PATH = Path(__file__).parent.parent / "purdue_menu.db"


def init_database():
    """
    Initialize the SQLite database with the menu items table.
    Creates the database file if it doesn't exist.
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create items table with all nutrition fields
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS menu_items (
            item_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            court TEXT NOT NULL,
            meal TEXT,
            station TEXT,
            serving_size TEXT,
            calories TEXT,
            calories_value INTEGER,
            total_fat TEXT,
            saturated_fat TEXT,
            trans_fat TEXT,
            cholesterol TEXT,
            sodium TEXT,
            total_carbohydrate TEXT,
            dietary_fiber TEXT,
            total_sugars TEXT,
            protein TEXT,
            protein_fat_ratio REAL,
            is_vegetarian INTEGER,
            nutrition_ready INTEGER,
            first_seen DATE NOT NULL,
            last_updated DATE NOT NULL,
            times_seen INTEGER DEFAULT 1,
            UNIQUE(item_id)
        )
    """)
    
    # Create index for faster lookups
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_name ON menu_items(name)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_court ON menu_items(court)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_meal ON menu_items(meal)
    """)
    
    conn.commit()
    conn.close()


def item_exists(item_id: str) -> bool:
    """
    Check if an item with the given ID exists in the database.
    
    Args:
        item_id: The unique item ID from the API
        
    Returns:
        True if item exists, False otherwise
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM menu_items WHERE item_id = ?", (item_id,))
    exists = cursor.fetchone() is not None
    conn.close()
    return exists


def get_item(item_id: str) -> Optional[Dict[str, Any]]:
    """
    Get an item from the database by ID.
    
    Args:
        item_id: The unique item ID from the API
        
    Returns:
        Dictionary with item data, or None if not found
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM menu_items WHERE item_id = ?", (item_id,))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return dict(row)
    return None


def insert_or_update_item(item_data: Dict[str, Any]) -> tuple[bool, bool]:
    """
    Insert a new item or update an existing one if values have changed.
    
    Args:
        item_data: Dictionary containing item data with 'Item_ID' key
        
    Returns:
        Tuple of (is_new, was_updated) where:
        - is_new: True if item was newly inserted
        - was_updated: True if existing item was updated with new values
    """
    item_id = item_data.get('Item_ID')
    if not item_id:
        # Try alternative field names
        item_id = item_data.get('ID') or item_data.get('item_id')
    
    if not item_id:
        return False, False
    
    # Check if item exists
    existing_item = get_item(item_id)
    current_date = datetime.now().date().isoformat()
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # The scraper returns data with nutrition fields at the top level
    # Build data dictionary for insertion/update
    db_data = {
        'item_id': item_id,
        'name': item_data.get('Name', ''),
        'court': item_data.get('Court', ''),
        'meal': item_data.get('Meal', ''),
        'station': item_data.get('Station', ''),
        'serving_size': item_data.get('Serving Size', 'N/A'),
        'calories': item_data.get('Calories', 'N/A'),
        'calories_value': item_data.get('Calories_Value'),
        'total_fat': item_data.get('Total Fat', 'N/A'),
        'saturated_fat': item_data.get('Saturated Fat', 'N/A'),
        'trans_fat': item_data.get('Trans Fat', 'N/A'),
        'cholesterol': item_data.get('Cholesterol', 'N/A'),
        'sodium': item_data.get('Sodium', 'N/A'),
        'total_carbohydrate': item_data.get('Total Carbohydrate', 'N/A'),
        'dietary_fiber': item_data.get('Dietary Fiber', 'N/A'),
        'total_sugars': item_data.get('Total Sugars', 'N/A'),
        'protein': item_data.get('Protein', 'N/A'),
        'protein_fat_ratio': item_data.get('Protein_Fat_Ratio_Value') or (item_data.get('Protein_Fat_Ratio') if isinstance(item_data.get('Protein_Fat_Ratio'), (int, float)) else None),
        'is_vegetarian': 1 if item_data.get('IsVegetarian') else 0,
        'nutrition_ready': 1 if item_data.get('NutritionReady') else 0,
        'last_updated': current_date,
    }
    
    is_new = existing_item is None
    was_updated = False
    
    if is_new:
        # Insert new item
        db_data['first_seen'] = current_date
        db_data['times_seen'] = 1
        
        cursor.execute("""
            INSERT INTO menu_items (
                item_id, name, court, meal, station, serving_size,
                calories, calories_value, total_fat, saturated_fat, trans_fat,
                cholesterol, sodium, total_carbohydrate, dietary_fiber,
                total_sugars, protein, protein_fat_ratio, is_vegetarian,
                nutrition_ready, first_seen, last_updated, times_seen
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            db_data['item_id'], db_data['name'], db_data['court'], db_data['meal'],
            db_data['station'], db_data['serving_size'], db_data['calories'],
            db_data['calories_value'], db_data['total_fat'], db_data['saturated_fat'],
            db_data['trans_fat'], db_data['cholesterol'], db_data['sodium'],
            db_data['total_carbohydrate'], db_data['dietary_fiber'], db_data['total_sugars'],
            db_data['protein'], db_data['protein_fat_ratio'], db_data['is_vegetarian'],
            db_data['nutrition_ready'], db_data['first_seen'], db_data['last_updated'],
            db_data['times_seen']
        ))
    else:
        # Update existing item if values changed
        # Check if any nutrition values have changed
        nutrition_changed = False
        for field in ['serving_size', 'calories', 'calories_value', 'total_fat', 'saturated_fat',
                     'trans_fat', 'cholesterol', 'sodium', 'total_carbohydrate', 'dietary_fiber',
                     'total_sugars', 'protein', 'protein_fat_ratio']:
            existing_val = existing_item.get(field)
            new_val = db_data.get(field)
            if existing_val != new_val:
                nutrition_changed = True
                break
        
        # Also check if name, court, or meal changed
        basic_info_changed = (
            existing_item.get('name') != db_data['name'] or
            existing_item.get('court') != db_data['court'] or
            existing_item.get('meal') != db_data['meal'] or
            existing_item.get('station') != db_data['station']
        )
        
        if nutrition_changed or basic_info_changed:
            was_updated = True
            # Increment times_seen
            new_times_seen = existing_item.get('times_seen', 1) + 1
            
            cursor.execute("""
                UPDATE menu_items SET
                    name = ?, court = ?, meal = ?, station = ?,
                    serving_size = ?, calories = ?, calories_value = ?,
                    total_fat = ?, saturated_fat = ?, trans_fat = ?,
                    cholesterol = ?, sodium = ?, total_carbohydrate = ?,
                    dietary_fiber = ?, total_sugars = ?, protein = ?,
                    protein_fat_ratio = ?, is_vegetarian = ?,
                    nutrition_ready = ?, last_updated = ?, times_seen = ?
                WHERE item_id = ?
            """, (
                db_data['name'], db_data['court'], db_data['meal'], db_data['station'],
                db_data['serving_size'], db_data['calories'], db_data['calories_value'],
                db_data['total_fat'], db_data['saturated_fat'], db_data['trans_fat'],
                db_data['cholesterol'], db_data['sodium'], db_data['total_carbohydrate'],
                db_data['dietary_fiber'], db_data['total_sugars'], db_data['protein'],
                db_data['protein_fat_ratio'], db_data['is_vegetarian'],
                db_data['nutrition_ready'], db_data['last_updated'], new_times_seen,
                item_id
            ))
        else:
            # Just update times_seen and last_updated
            new_times_seen = existing_item.get('times_seen', 1) + 1
            cursor.execute("""
                UPDATE menu_items SET times_seen = ?, last_updated = ?
                WHERE item_id = ?
            """, (new_times_seen, db_data['last_updated'], item_id))
    
    conn.commit()
    conn.close()
    return is_new, was_updated


def get_all_items(court: Optional[str] = None, meal: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Get all items from the database, optionally filtered by court or meal.
    
    Args:
        court: Filter by dining court name (optional)
        meal: Filter by meal name (optional)
        
    Returns:
        List of item dictionaries
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    query = "SELECT * FROM menu_items WHERE 1=1"
    params = []
    
    if court:
        query += " AND court = ?"
        params.append(court)
    
    if meal:
        query += " AND meal = ?"
        params.append(meal)
    
    query += " ORDER BY name"
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    
    return [dict(row) for row in rows]


def get_database_stats() -> Dict[str, Any]:
    """
    Get statistics about the database.
    
    Returns:
        Dictionary with database statistics
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    stats = {}
    
    # Total items
    cursor.execute("SELECT COUNT(*) FROM menu_items")
    stats['total_items'] = cursor.fetchone()[0]
    
    # Items by court
    cursor.execute("""
        SELECT court, COUNT(*) as count 
        FROM menu_items 
        GROUP BY court 
        ORDER BY count DESC
    """)
    stats['by_court'] = dict(cursor.fetchall())
    
    # Items by meal
    cursor.execute("""
        SELECT meal, COUNT(*) as count 
        FROM menu_items 
        GROUP BY meal 
        ORDER BY count DESC
    """)
    stats['by_meal'] = dict(cursor.fetchall())
    
    # Items with nutrition data
    cursor.execute("""
        SELECT COUNT(*) 
        FROM menu_items 
        WHERE calories_value IS NOT NULL
    """)
    stats['with_calories'] = cursor.fetchone()[0]
    
    # Most recent update
    cursor.execute("SELECT MAX(last_updated) FROM menu_items")
    stats['last_updated'] = cursor.fetchone()[0]
    
    conn.close()
    return stats
