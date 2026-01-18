"""
Main entry point for the Purdue menu scraper.
"""
import time
from datetime import date

from core.config import DINING_COURTS, MAX_CONCURRENT_WORKERS, SAVE_DEBUG_JSON
from core.scrapers import scrape_site_api, scrape_site_html
from core.utils import (
    save_to_csv, sort_data_by_calories, sort_data_by_real_food_calories,
    sort_data_by_protein_fat_ratio, print_summary, filter_nutrition_data,
    group_data_by_meal, calculate_protein_fat_ratio
)
from core.database import init_database, insert_or_update_item, get_database_stats


def main():
    """
    Main execution function.
    """
    # Set the date to scrape
    # NOTE: The API seems to only have data for the *current* date,
    # not future dates. Using date.today() is the most reliable.
    
    # scrape_date = date(2025, 11, 13)  # This might fail if the date is in the future
    
    # Using the computer's current date
    scrape_date = date.today()
    
    # Choose scraping method: 'api' or 'html'
    # 'api' - Recommended: Fetches nutrition data from API endpoints (tested and working)
    # 'html' - Alternative: Scrapes HTML pages (menu links loaded dynamically, may not work)
    SCRAPING_METHOD = 'api'  # Change to 'html' for HTML scraping
    
    print(f"--- Scraping menu for date: {scrape_date} ---")
    print(f"--- Using {SCRAPING_METHOD.upper()} scraping method ---\n")
    
    start_time = time.time()
    
    if SCRAPING_METHOD == 'html':
        all_data = scrape_site_html(scrape_date)
    else:
        all_data = scrape_site_api(scrape_date, max_workers=MAX_CONCURRENT_WORKERS, save_debug_json=SAVE_DEBUG_JSON)
    
    if all_data:
        # Initialize database
        print("\n--- Initializing database ---")
        init_database()
        
        # Calculate protein-to-fat ratio for all items before database insertion
        for item in all_data:
            ratio = calculate_protein_fat_ratio(item)
            if ratio is not None:
                if ratio == float('inf'):
                    item['Protein_Fat_Ratio'] = '∞'
                    item['Protein_Fat_Ratio_Value'] = None
                    item['Protein_Fat_Ratio_IsInfinite'] = True
                else:
                    item['Protein_Fat_Ratio'] = f"{ratio:.2f}"
                    item['Protein_Fat_Ratio_Value'] = ratio
                    item['Protein_Fat_Ratio_IsInfinite'] = False
            else:
                item['Protein_Fat_Ratio'] = 'N/A'
                item['Protein_Fat_Ratio_Value'] = None
                item['Protein_Fat_Ratio_IsInfinite'] = False
        
        # Update database with scraped items
        print("\n--- Updating database with scraped items ---")
        new_items = 0
        updated_items = 0
        
        for item in all_data:
            is_new, was_updated = insert_or_update_item(item)
            if is_new:
                new_items += 1
            elif was_updated:
                updated_items += 1
        
        print(f"  New items added: {new_items}")
        print(f"  Existing items updated: {updated_items}")
        print(f"  Total items processed: {len(all_data)}")
        
        # Display database statistics
        stats = get_database_stats()
        print(f"\n--- Database Statistics ---")
        print(f"  Total items in database: {stats['total_items']}")
        print(f"  Items with calories: {stats['with_calories']}")
        print(f"  Last updated: {stats['last_updated']}")
        if stats['by_court']:
            print(f"  Items by court: {dict(list(stats['by_court'].items())[:3])}...")
        
        filtered_data = filter_nutrition_data(all_data, remove_all_na=True, remove_zero_calories=True, remove_fruits_vegetables=True)
        
        if not filtered_data:
            print(f"\n--- No nutrition data found for any court on {scrape_date} ---")
            return
        
        sorted_data = sort_data_by_calories(filtered_data)
        save_to_csv(sorted_data)
        
        meals_data = group_data_by_meal(filtered_data)
        meal_types = ['Lunch', 'Late Lunch', 'Dinner', 'Breakfast', 'Brunch']
        
        for meal_name in meal_types:
            if meal_name in meals_data:
                meal_items = meals_data[meal_name]
                if not meal_items:
                    continue
                
                filename_meal = meal_name.replace(' ', '_').lower()
                
                meal_sorted_calories = sort_data_by_calories(meal_items)
                save_to_csv(meal_sorted_calories, filename=f"menu_database_{filename_meal}_calories.csv")
                
                meal_real_food = sort_data_by_real_food_calories(meal_items)
                if meal_real_food:
                    save_to_csv(meal_real_food, filename=f"menu_database_{filename_meal}_real_food.csv")
                
                meal_ratio = sort_data_by_protein_fat_ratio(meal_items)
                if meal_ratio:
                    save_to_csv(meal_ratio, filename=f"menu_database_{filename_meal}_protein_fat_ratio.csv")
        
        real_food_sorted = sort_data_by_real_food_calories(filtered_data)
        if real_food_sorted:
            save_to_csv(real_food_sorted, filename="menu_database_real_food_all_meals.csv")
        
        ratio_sorted = sort_data_by_protein_fat_ratio(filtered_data)
        save_to_csv(ratio_sorted, filename="menu_database_protein_fat_ratio_all_meals.csv")
        
        print_summary(sorted_data, top_n=15)
        
        elapsed_time = time.time() - start_time
        print(f"\n--- Completed in {elapsed_time:.2f} seconds ---")
    else:
        print(f"\n--- No data found for any court on {scrape_date} ---")


if __name__ == "__main__":
    main()
