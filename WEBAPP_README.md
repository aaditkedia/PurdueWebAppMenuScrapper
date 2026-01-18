# Purdue Menu Scraper Web App

A beautiful, interactive web application for viewing and ranking Purdue dining hall menu items by nutrition.

## Features

- 🍽️ **Browse Menu Items** - View all available items for any date
- 📊 **Multiple Rankings** - Sort by calories, real food calories, or protein-to-fat ratio
- 🏛️ **Filter by Dining Hall** - Choose from Wiley, Earhart, Hillenbrand, Windsor, or Ford
- ⏰ **Filter by Meal** - Breakfast, Brunch, Lunch, Late Lunch, or Dinner
- 🔍 **Search** - Quick search through menu items
- 📱 **Responsive Design** - Works on desktop, tablet, and mobile devices
- ⚡ **Fast & Cached** - Menu data is cached for 5 minutes to reduce API calls

## Installation

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the Web App**
   ```bash
   python api.py
   ```

3. **Open in Browser**
   - Navigate to: `http://localhost:5000`
   - The app will automatically load today's menu

## Usage

### Basic Usage
1. Select a date (defaults to today)
2. Optionally filter by meal type and dining hall
3. Choose sorting method:
   - **Lowest Calories** - All items sorted by calories
   - **Real Food** - Only dishes/entrees (excludes condiments)
   - **Protein/Fat Ratio** - Highest protein-to-fat ratio first
4. Click "Load Menu" or it will auto-load

### Advanced Features
- **Search Bar** - Type to search items by name, court, or meal
- **Real Food Filter** - Checkbox to show only "real food" items
- **Statistics** - View total items, average calories, and items shown

## API Endpoints

The Flask backend provides several REST API endpoints:

- `GET /api/menu` - Get menu data
  - Query params: `date`, `meal`, `court`, `sort`
  
- `GET /api/menu/meals` - Get available meals for a date
  
- `GET /api/menu/stats` - Get statistics about menu data

## Project Structure

```
WescraperMenuScript/
├── api.py                 # Flask backend server
├── templates/
│   └── index.html        # Main HTML page
├── static/
│   ├── css/
│   │   └── style.css     # Styling
│   └── js/
│       └── app.js        # Frontend JavaScript
├── config.py             # Configuration
├── scrapers.py           # Scraping logic
├── parsers.py            # Data parsing
├── utils.py              # Utility functions
├── main.py               # Original CLI script
└── requirements.txt      # Python dependencies
```

## Development

### Running in Debug Mode
The Flask app runs in debug mode by default. To disable:
- Edit `api.py` and change `app.run(debug=True, ...)` to `app.run(debug=False, ...)`

### Caching
Menu data is cached in memory for 5 minutes to reduce API calls to Purdue's servers. Adjust `CACHE_DURATION` in `api.py` if needed.

### Styling
Edit `static/css/style.css` to customize the appearance.

### Frontend Logic
Edit `static/js/app.js` to modify interactive behavior.

## Troubleshooting

**Port Already in Use:**
- Change the port in `api.py`: `app.run(..., port=5001)`

**No Data Loading:**
- Check that the date is valid (API only has current day data)
- Verify you're connected to the internet
- Check browser console for errors

**Module Not Found:**
- Make sure all dependencies are installed: `pip install -r requirements.txt`

## Notes

- The Purdue API typically only provides data for the current date
- Menu data is refreshed every 5 minutes (cache duration)
- The web app uses your existing Python scraping code - no need to rewrite anything!

## Future Enhancements

Potential features to add:
- User preferences (save favorite items)
- Meal planning
- Export to CSV from web interface
- Dark mode
- Compare multiple dining halls side-by-side
- Nutrition goals tracking
