"""
Parsing functions for extracting nutrition data from various formats.
"""
import re
from bs4 import BeautifulSoup
from .config import NUTRITION_FIELDS


def parse_item_nutrition(item):
    """
    Parses the "Nutrition" list from the API response for a single item.
    """
    # Pre-fill all fields with 'N/A' to handle missing data.
    food_data = {field: "N/A" for field in NUTRITION_FIELDS}
    food_data['Calories_Value'] = None  # Special field for sorting

    if not item.get('Nutrition'):
        return food_data

    nutrition_facts_count = len(item.get('Nutrition', []))

    # Map API field names to our standard field names
    field_mapping = {
        'Total fat': 'Total Fat',
        'Saturated fat': 'Saturated Fat',
        'Trans fat': 'Trans Fat',
        'Sugar': 'Total Sugars',
        'Added Sugar': 'Total Sugars',  # Some items might have both
    }

    for fact in item['Nutrition']:
        label = fact.get('Name')
        # Get value, but fall back to LabelValue if Value is None
        value = fact.get('Value')
        if value is None:
            value = fact.get('LabelValue')
        
        # Normalize the label to match our fields (handle case variations)
        normalized_label = field_mapping.get(label, label)
        
        # Case-insensitive match for nutrition fields
        matched_field = None
        for field in NUTRITION_FIELDS:
            if normalized_label.lower() == field.lower():
                matched_field = field
                break
        
        if matched_field:
            food_data[matched_field] = value
            
            # Special handling for Calories
            if matched_field == 'Calories':
                if value is not None:
                    # Extract numeric value from string if needed
                    if isinstance(value, (int, float)):
                        food_data['Calories_Value'] = int(value)
                    else:
                        cal_match = re.search(r'\d+', str(value))
                        if cal_match:
                            food_data['Calories_Value'] = int(cal_match.group(0))
    
    return food_data


def parse_item_page_html(html):
    """
    Parses nutrition facts from an item detail HTML page.
    Extracts data from the HTML structure using CSS classes.
    """
    soup = BeautifulSoup(html, "html.parser")
    food_data = {field: "N/A" for field in NUTRITION_FIELDS}
    food_data["Calories_Value"] = None

    # First, try to extract calories from the special calories section
    calories_section = soup.find(class_="nutrition-feature-calories")
    if calories_section:
        calories_text = calories_section.get_text(strip=True)
        cal_match = re.search(r'\d+', calories_text)
        if cal_match:
            calories_value = cal_match.group(0)
            food_data['Calories'] = calories_value
            food_data['Calories_Value'] = int(calories_value)

    # Parse nutrition table rows
    nutrition_rows = soup.find_all(class_=re.compile("nutrition-table-row"))
    
    for row in nutrition_rows:
        # Find the label (usually in span.table-row-label)
        label_elem = row.find(class_="table-row-label")
        if not label_elem:
            # Fallback: try to find text that looks like a label
            label_elem = row.find(string=re.compile(r'^(Total Fat|Saturated Fat|Trans Fat|Cholesterol|Sodium|Total Carbohydrate|Dietary Fiber|Total Sugars|Protein|Serving Size)', re.IGNORECASE))
            if label_elem:
                label_elem = label_elem.parent if hasattr(label_elem, 'parent') else None
        
        if label_elem:
            label_text = label_elem.get_text(strip=True) if hasattr(label_elem, 'get_text') else str(label_elem).strip()
            
            # Find the value (usually in span.table-row-labelValue)
            value_elem = row.find(class_="table-row-labelValue")
            if not value_elem:
                # Fallback: try to find text that looks like a value (numbers with units)
                value_elem = row.find(string=re.compile(r'\d+.*?(g|mg|%|cal)', re.IGNORECASE))
                if value_elem:
                    value_elem = value_elem.parent if hasattr(value_elem, 'parent') else value_elem
            
            if value_elem:
                value_text = value_elem.get_text(strip=True) if hasattr(value_elem, 'get_text') else str(value_elem).strip()
                
                # Match label to our nutrition fields
                for field in NUTRITION_FIELDS:
                    # Handle variations in field names
                    if field == "Saturated Fat" and "Saturated" in label_text and "Fat" in label_text:
                        food_data[field] = value_text
                        break
                    elif field == "Trans Fat" and "Trans" in label_text and "Fat" in label_text:
                        food_data[field] = value_text
                        break
                    elif field == "Total Fat" and label_text.lower().startswith("total fat"):
                        food_data[field] = value_text
                        break
                    elif field == "Total Carbohydrate" and "Total" in label_text and "Carbohydrate" in label_text:
                        food_data[field] = value_text
                        break
                    elif field == "Total Sugars" and "Sugar" in label_text:
                        food_data[field] = value_text
                        break
                    elif field == "Serving Size" and "Serving" in label_text and "Size" in label_text:
                        food_data[field] = value_text
                        break
                    elif field.lower() in label_text.lower() and field != "Calories":
                        food_data[field] = value_text
                        break

    # Fallback: if we still haven't found calories, try the generic approach
    if food_data['Calories'] == "N/A":
        for field in NUTRITION_FIELDS:
            label_node = soup.find(string=re.compile(rf"^{re.escape(field)}\b", re.IGNORECASE))
            if label_node:
                # Try to find a nearby value (sibling or parent/sibling)
                value = None
                # Check next sibling text
                if label_node.next_sibling and isinstance(label_node.next_sibling, str):
                    candidate = label_node.next_sibling.strip()
                    if candidate:
                        value = candidate
                # Check parent then next sibling
                if not value and label_node.parent:
                    sibling = label_node.parent.find_next(string=True)
                    if sibling:
                        candidate = sibling.strip()
                        if candidate and candidate.lower() != field.lower():
                            value = candidate
                if value and food_data[field] == "N/A":
                    food_data[field] = value
                    if field == "Calories":
                        cal_match = re.search(r"\d+", str(value))
                        if cal_match:
                            food_data["Calories_Value"] = int(cal_match.group(0))

    return food_data


def extract_meal_name_from_page(soup):
    """
    Extracts the meal name from a menu page (e.g., "Dinner 5pm - 9pm").
    """
    # Try to find meal information in the page
    # Look for common patterns like "Dinner", "Breakfast", etc.
    meal_section = soup.find(class_=re.compile("meal|time", re.IGNORECASE))
    if meal_section:
        meal_text = meal_section.get_text(strip=True)
        # Extract meal name (e.g., "Dinner" from "Dinner 5pm - 9pm")
        for meal in ["Breakfast", "Lunch", "Late Lunch", "Dinner", "Brunch"]:
            if meal.lower() in meal_text.lower():
                return meal
    
    # Fallback: check page title or h1/h2 tags
    title_tag = soup.find('title')
    if title_tag:
        title_text = title_tag.get_text()
        for meal in ["Breakfast", "Lunch", "Late Lunch", "Dinner", "Brunch"]:
            if meal.lower() in title_text.lower():
                return meal
    
    return "Unknown Meal"


def extract_station_name_from_context(link_element):
    """
    Extracts the station name by looking at parent elements or nearby elements.
    """
    # Try to find a station container or heading
    parent = link_element.parent
    for _ in range(5):  # Go up max 5 levels
        if parent:
            station_heading = parent.find(class_=re.compile("station|section", re.IGNORECASE))
            if station_heading:
                return station_heading.get_text(strip=True)
            parent = parent.parent
    return "Unknown Station"
