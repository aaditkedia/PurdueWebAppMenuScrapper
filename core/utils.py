"""
Utility functions for saving data and helper operations.
"""
import csv
import re
from pathlib import Path
from .config import NUTRITION_FIELDS


def save_to_csv(data, filename="menu_database.csv"):
    """
    Saves the final sorted data to a CSV file.
    """
    # If filename doesn't have a path, save to output folder
    if '/' not in filename and '\\' not in filename:
        output_dir = Path(__file__).parent.parent / "output"
        output_dir.mkdir(exist_ok=True)
        filename = str(output_dir / filename)
    if not data:
        return

    # Calculate protein-to-fat ratio for all items before saving
    # Also do a final check to remove any 0 calorie items that might have slipped through
    data_with_ratio = []
    zero_cal_removed = 0
    
    for item in data:
        # Final safety check: remove any items with 0 calories
        calories_value = item.get('Calories_Value')
        calories_str = item.get('Calories', "N/A")
        
        has_zero_cal = False
        if calories_value is not None:
            try:
                if float(calories_value) == 0.0:
                    has_zero_cal = True
            except (ValueError, TypeError):
                pass
        
        if not has_zero_cal and calories_str and calories_str != "N/A":
            try:
                cal_str_clean = str(calories_str).replace(',', '').strip()
                cal_match = re.search(r'(\d+\.?\d*)', cal_str_clean)
                if cal_match:
                    if float(cal_match.group(1)) == 0.0:
                        has_zero_cal = True
            except (ValueError, TypeError, AttributeError):
                pass
        
        if has_zero_cal:
            zero_cal_removed += 1
            continue  # Skip this item
        
        item_copy = item.copy()
        ratio = calculate_protein_fat_ratio(item)
        if ratio is not None:
            if ratio == float('inf'):
                item_copy['Protein_Fat_Ratio'] = '∞'
            else:
                item_copy['Protein_Fat_Ratio'] = f"{ratio:.2f}"
        else:
            item_copy['Protein_Fat_Ratio'] = 'N/A'
        data_with_ratio.append(item_copy)
    
    # Define the full CSV header, including our custom fields
    fieldnames = ['Name', 'Court', 'Meal'] + NUTRITION_FIELDS + ['Calories_Value', 'Protein_Fat_Ratio']
    
    print(f"\nSaving {len(data)} items to {filename}...")
    
    try:
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            
            # Write the header row
            writer.writeheader()
            
            # Write all the food data rows (with ratio calculated, 0 calories already filtered out)
            writer.writerows(data_with_ratio)
        
    except Exception as e:
        import traceback
        print(f"Error saving CSV file: {e}")
        traceback.print_exc()
        raise
    
    print("--- Save complete! ---")


def filter_nutrition_data(data, remove_all_na=True, remove_zero_calories=True, remove_fruits_vegetables=True):
    """
    Filters out items that have all nutrition values as N/A, 0 calories, and/or fruits/vegetables.
    
    Args:
        data: List of food items
        remove_all_na: If True, removes items where all nutrition fields are N/A
        remove_zero_calories: If True, removes items with 0 calories
        remove_fruits_vegetables: If True, removes fruits and vegetables
    
    Returns:
        Filtered list of food items
    """
    if not remove_all_na and not remove_zero_calories and not remove_fruits_vegetables:
        return data
    
    filtered_data = []
    removed_na_count = 0
    removed_zero_cal_count = 0
    removed_fruit_veg_count = 0
    
    for item in data:
        # Check if it's a fruit or vegetable
        is_fruit_veg = is_fruit_or_vegetable(item) if remove_fruits_vegetables else False
        # Check if ALL nutrition fields are N/A (excluding metadata fields)
        all_na = True
        if remove_all_na:
            for field in NUTRITION_FIELDS:
                value = item.get(field, "N/A")
                if value != "N/A" and value is not None and str(value).strip() != "":
                    all_na = False
                    break
            
            # Also check Calories_Value
            if item.get('Calories_Value') is not None:
                all_na = False
        
        # Check for zero calories (more robust detection)
        has_zero_calories = False
        if remove_zero_calories:
            calories_value = item.get('Calories_Value')
            calories_str = item.get('Calories', "N/A")
            
            # Check Calories_Value field (handles int 0, float 0.0, etc.)
            if calories_value is not None:
                try:
                    # Convert to float to handle both int and float
                    cal_val = float(calories_value)
                    if cal_val == 0.0:
                        has_zero_calories = True
                except (ValueError, TypeError):
                    pass
            
            # Also check Calories string field (handles "0", "0.0", "0 cal", etc.)
            if not has_zero_calories and calories_str and calories_str != "N/A":
                try:
                    # Extract number from string (handles "0", "0.0", "0 cal", "0.0g", etc.)
                    cal_str_clean = str(calories_str).replace(',', '').strip()
                    # Remove units and extract number
                    cal_match = re.search(r'(\d+\.?\d*)', cal_str_clean)
                    if cal_match:
                        cal_num = float(cal_match.group(1))
                        if cal_num == 0.0:
                            has_zero_calories = True
                except (ValueError, TypeError, AttributeError):
                    pass
        
        # Keep item if it doesn't match removal criteria
        if not all_na and not has_zero_calories and not is_fruit_veg:
            filtered_data.append(item)
        else:
            if all_na:
                removed_na_count += 1
            if has_zero_calories:
                removed_zero_cal_count += 1
            if is_fruit_veg:
                removed_fruit_veg_count += 1
    
    
    return filtered_data


def is_fruit_or_vegetable(item):
    """
    Determines if an item is a fruit or vegetable.
    """
    name = item.get('Name', '').lower()
    
    # Common fruits
    fruits = [
        'apple', 'banana', 'bananas', 'orange', 'oranges', 'mandarin',
        'strawberry', 'strawberries', 'blueberry', 'blueberries',
        'raspberry', 'raspberries', 'blackberry', 'blackberries',
        'grape', 'grapes', 'watermelon', 'mango', 'mangoes',
        'pineapple', 'peach', 'peaches', 'pear', 'pears',
        'cherry', 'cherries', 'plum', 'plums', 'kiwi', 'kiwis',
        'cantaloupe', 'honeydew', 'berry', 'berries', 'fruit cocktail',
        'fruit mix', 'mixed fruit', 'fruit salad'
    ]
    
    # Common vegetables
    vegetables = [
        'broccoli', 'carrot', 'carrots', 'cauliflower', 'celery',
        'corn', 'cucumber', 'cucumbers', 'eggplant', 'green beans',
        'lettuce', 'mushroom', 'mushrooms', 'onion', 'onions',
        'peas', 'pepper', 'peppers', 'potato', 'potatoes',
        'spinach', 'squash', 'tomato', 'tomatoes', 'zucchini',
        'asparagus', 'beets', 'cabbage', 'kale', 'radish',
        'turnip', 'brussels sprouts', 'artichoke', 'avocado',
        'bell pepper', 'jalapeno', 'jalapeño', 'poblano',
        'vegetable', 'vegetables', 'veggie', 'veggies',
        'stir fry vegetables', 'roasted vegetables', 'steamed vegetables',
        'mixed vegetables', 'vegetable mix', 'california vegetables',
        'monterey vegetables', 'tossed vegetable salad'
    ]
    
    # Check if name contains fruit or vegetable keywords
    for fruit in fruits:
        if fruit in name:
            return True
    
    for veg in vegetables:
        if veg in name:
            return True
    
    return False


def is_real_food_item(item):
    """
    Determines if an item is a "real food" dish/entree vs a condiment/sauce/topping.
    Excludes: sauces, dressings, seasonings, toppings, condiments, fruits, vegetables, etc.
    """
    name = item.get('Name', '').lower()
    
    # First check if it's a fruit or vegetable
    if is_fruit_or_vegetable(item):
        return False
    
    # Keywords that indicate non-food items (condiments, sauces, seasonings, etc.)
    exclude_keywords = [
        'sauce', 'dressing', 'seasoning', 'seasoned', 'seasonings', 'topping', 'toppers', 'condiment',
        'relish', 'salsa', 'ketchup', 'mustard', 'mayo', 'mayonnaise',
        'butter', 'margarine', 'syrup', 'jelly', 'jam', 'cream cheese',
        'pepper', 'salt', 'spice', 'spices', 'herb', 'herbs', 'garlic', 'onion',
        'lemon wedge', 'lime wedge', 'chamoy', 'hot sauce', 'bbq sauce',
        'teriyaki', 'stir fry sauce', 'orange sauce', 'cilantro chutney',
        'tomatoes', 'lettuce', 'onions', 'peppers', 'jalapeno',
        'cheese', 'shredded', 'grated', 'parmesan', 'cheddar',
        'bread', 'bun', 'tortilla', 'bagel', 'muffin',
        'bar', 'salad bar', 'deli bar', 'pasta bar', 'pizza bar',
        'italian ice', 'ice', 'gelatin', 'powdered sugar', 'sugar',
        'cumin', 'paprika', 'cinnamon', 'nutmeg', 'oregano', 'basil', 'thyme',
        'rosemary', 'sage', 'dill', 'parsley', 'coriander', 'curry', 'turmeric',
        'chili powder', 'cayenne', 'red pepper flakes', 'black pepper', 'white pepper',
        'garlic powder', 'onion powder', 'ginger powder', 'allspice', 'cardamom',
        'fennel', 'caraway', 'bay leaf', 'bay leaves'
    ]
    
    # Check if name contains any exclude keywords
    for keyword in exclude_keywords:
        if keyword in name:
            return False
    
    # Check serving size - very small servings are likely condiments
    serving_size = item.get('Serving Size', '').lower()
    if serving_size:
        # If serving is very small (teaspoon, tablespoon, etc.), likely not a main dish
        small_servings = ['tsp', 'teaspoon', 'tbsp', 'tablespoon', 'dash', 'pinch', 'wedge', 'slice']
        if any(serving in serving_size for serving in small_servings):
            # But allow some exceptions like "whole" items
            if 'whole' not in serving_size and 'each' not in serving_size.lower():
                # Check if calories are very low (< 50), likely a condiment
                calories_val = item.get('Calories_Value')
                if calories_val is not None and calories_val < 50:
                    return False
    
    return True


def calculate_protein_fat_ratio(item):
    """
    Calculates a diet-friendly score: Protein / (Fat + Carbs * 0.25).
    This formula rewards high protein while penalizing both fat and carbs,
    making it better for classic dieting than simple protein-to-fat ratio.
    Carbs are weighted at 0.25x because they're less calorie-dense than fat.
    Returns the score as a float, or None if can't calculate.
    """
    try:
        protein_str = str(item.get('Protein', 'N/A')).strip()
        fat_str = str(item.get('Total Fat', 'N/A')).strip()
        carbs_str = str(item.get('Total Carbohydrate', 'N/A')).strip()
        
        # Extract numeric values
        protein = None
        fat = None
        carbs = None
        
        if protein_str != 'N/A' and protein_str:
            # Extract number from string like "11g" or "11.0"
            protein_match = re.search(r'(\d+\.?\d*)', protein_str)
            if protein_match:
                protein = float(protein_match.group(1))
        
        if fat_str != 'N/A' and fat_str:
            fat_match = re.search(r'(\d+\.?\d*)', fat_str)
            if fat_match:
                fat = float(fat_match.group(1))
        
        if carbs_str != 'N/A' and carbs_str:
            carbs_match = re.search(r'(\d+\.?\d*)', carbs_str)
            if carbs_match:
                carbs = float(carbs_match.group(1))
        
        # Use 0 for missing fat/carbs in denominator calculation
        fat_value = fat if fat is not None else 0
        carbs_value = carbs if carbs is not None else 0
        
        # Calculate diet score: Protein / (Fat + Carbs * 0.25)
        # This penalizes high carbs while still rewarding protein
        denominator = fat_value + (carbs_value * 0.25)
        
        if protein is not None and protein > 0:
            if denominator > 0:
                return protein / denominator
            else:
                # If no fat and no carbs, return a very high score
                return float('inf')
        
    except (ValueError, TypeError, AttributeError):
        pass
    
    return None


def sort_data_by_calories(data):
    """
    Sorts food items by calories (items without calories first, then by lowest to highest).
    """
    sorted_data = sorted(
        data,
        key=lambda item: (item['Calories_Value'] is not None, item['Calories_Value'] or 0)
    )
    return sorted_data


def sort_data_by_real_food_calories(data):
    """
    Sorts "real food" items (dishes/entrees, not condiments) by calories.
    Filters out condiments, sauces, and toppings first.
    """
    real_food = [item for item in data if is_real_food_item(item)]
    
    sorted_data = sorted(
        real_food,
        key=lambda item: (item['Calories_Value'] is not None, item['Calories_Value'] or 0)
    )
    return sorted_data


def sort_data_by_protein_fat_ratio(data):
    """
    Sorts food items by diet score: Protein / (Fat + Carbs * 0.25).
    This score rewards high protein while penalizing both fat and carbs.
    Items are sorted highest score first. Items with no score are placed at the end.
    """
    def get_ratio(item):
        ratio = calculate_protein_fat_ratio(item)
        if ratio is None:
            return (False, 0)  # Put items without ratio at end
        elif ratio == float('inf'):
            return (True, float('inf'))  # Highest priority for infinite ratio
        else:
            return (True, ratio)
    
    sorted_data = sorted(
        data,
        key=lambda item: get_ratio(item),
        reverse=True  # Highest ratio first
    )
    return sorted_data


def group_data_by_meal(data):
    """
    Groups food items by meal type.
    Returns a dictionary: {meal_name: [items]}
    """
    meals = {}
    for item in data:
        meal = item.get('Meal', 'Unknown')
        if meal not in meals:
            meals[meal] = []
        meals[meal].append(item)
    return meals


def create_meal_rankings(data, meal_name, top_n=10):
    """
    Creates rankings for a specific meal, showing best options by dining hall.
    Returns sorted list of items for that meal.
    """
    meal_items = [item for item in data if item.get('Meal', '').lower() == meal_name.lower()]
    
    if not meal_items:
        return []
    
    # Sort by calories (lowest first)
    sorted_items = sort_data_by_calories(meal_items)
    
    return sorted_items


def print_meal_rankings_by_hall(data, meal_name, top_n=10):
    """
    Prints rankings for a specific meal, grouped by dining hall.
    Shows the best options at each hall for that meal.
    """
    meal_items = [item for item in data if item.get('Meal', '').lower() == meal_name.lower()]
    
    if not meal_items:
        print(f"\n  No items found for {meal_name}")
        return
    
    # Group by court
    by_court = {}
    for item in meal_items:
        court = item.get('Court', 'Unknown')
        if court not in by_court:
            by_court[court] = []
        by_court[court].append(item)
    
    # Sort items in each court by calories
    for court in by_court:
        by_court[court] = sort_data_by_calories(by_court[court])
    
    print(f"\n{'='*70}")
    print(f"  {meal_name.upper()} - Best Options by Dining Hall")
    print(f"{'='*70}")
    
    for court in sorted(by_court.keys()):
        court_items = by_court[court]
        real_food_items = [item for item in court_items if is_real_food_item(item)]
        
        if real_food_items:
            print(f"\n  {court}:")
            print(f"    Top {min(top_n, len(real_food_items))} Lowest Calorie Options:")
            for i, item in enumerate(real_food_items[:top_n], 1):
                calories = item.get('Calories', 'N/A')
                protein = item.get('Protein', 'N/A')
                ratio = calculate_protein_fat_ratio(item)
                ratio_str = f" (Diet Score: {ratio:.2f})" if ratio and ratio != float('inf') else ""
                print(f"      {i}. {item['Name']} - {calories} cal, {protein}g protein{ratio_str}")
        else:
            print(f"\n  {court}: No real food items available")


def print_summary(data, top_n=15):
    """
    Prints a comprehensive summary with rankings for each meal type.
    """
    if not data:
        return
    
    # Count items by court
    court_counts = {}
    meal_counts = {}
    for item in data:
        court = item.get('Court', 'Unknown')
        meal = item.get('Meal', 'Unknown')
        court_counts[court] = court_counts.get(court, 0) + 1
        meal_counts[meal] = meal_counts.get(meal, 0) + 1
    
    
    # Comprehensive meal-specific rankings
    meal_types = ['Breakfast', 'Brunch', 'Lunch', 'Late Lunch', 'Dinner']
    
    for meal_name in meal_types:
        meal_items = [item for item in data if item.get('Meal', '').lower() == meal_name.lower()]
        
        if not meal_items:
            continue
        
        print(f"\n{'='*70}")
        print(f"  {meal_name.upper()} - Complete Rankings")
        print(f"{'='*70}")
        
        # Ranking 1: Lowest Calories (All Items)
        sorted_calories = sort_data_by_calories(meal_items)
        print(f"\n  Top {min(top_n, len(sorted_calories))} Lowest Calorie Items ({meal_name}):")
        for i, item in enumerate(sorted_calories[:top_n], 1):
            calories = item.get('Calories', 'N/A')
            court = item.get('Court', 'Unknown')
            print(f"    {i}. {item['Name']} ({court}) - {calories} cal")
        
        # Ranking 2: Lowest Calories (Real Food Only)
        sorted_real_food = sort_data_by_real_food_calories(meal_items)
        if sorted_real_food:
            print(f"\n  Top {min(top_n, len(sorted_real_food))} Lowest Calorie Real Food ({meal_name}):")
            for i, item in enumerate(sorted_real_food[:top_n], 1):
                calories = item.get('Calories', 'N/A')
                protein = item.get('Protein', 'N/A')
                court = item.get('Court', 'Unknown')
                print(f"    {i}. {item['Name']} ({court}) - {calories} cal, {protein}g protein")
        else:
            print(f"\n  No real food items found for {meal_name}.")
        
        # Ranking 3: Best Diet Score (Protein / (Fat + Carbs * 0.25))
        sorted_ratio = sort_data_by_protein_fat_ratio(meal_items)
        valid_ratio_items = [item for item in sorted_ratio if calculate_protein_fat_ratio(item) is not None]
        if valid_ratio_items:
            print(f"\n  Top {min(top_n, len(valid_ratio_items))} Best Diet Score ({meal_name}):")
            for i, item in enumerate(valid_ratio_items[:top_n], 1):
                ratio = calculate_protein_fat_ratio(item)
                protein = item.get('Protein', 'N/A')
                fat = item.get('Total Fat', 'N/A')
                carbs = item.get('Total Carbohydrate', 'N/A')
                calories = item.get('Calories', 'N/A')
                court = item.get('Court', 'Unknown')
                
                if ratio is not None:
                    ratio_str = f"{ratio:.2f}" if ratio != float('inf') else "∞"
                    print(f"    {i}. {item['Name']} ({court}) - Diet Score: {ratio_str} | {protein}g protein, {fat}g fat, {carbs}g carbs, {calories} cal")
        else:
            print(f"\n  No items with valid nutrition data found for {meal_name}.")
        
        # Ranking 4: Best Options by Dining Hall
        print(f"\n  Best Options by Dining Hall ({meal_name}):")
        print_meal_rankings_by_hall(data, meal_name, top_n=5)
