// Global state
let currentData = [];
let filteredData = [];

// Helper function to format nutrition values to 1 decimal place
function formatNutritionValue(value) {
    if (value === null || value === undefined || value === 'N/A' || value === '') {
        return 'N/A';
    }
    
    // If it's already a number, format it
    if (typeof value === 'number') {
        return value.toFixed(1);
    }
    
    // If it's a string, try to extract the number and format it
    const numMatch = String(value).match(/(\d+\.?\d*)/);
    if (numMatch) {
        const num = parseFloat(numMatch[1]);
        return isNaN(num) ? 'N/A' : num.toFixed(1);
    }
    
    return 'N/A';
}

// Convert serving size to grams
function convertServingSizeToGrams(servingSize) {
    if (!servingSize || servingSize === 'N/A' || servingSize === '') {
        return null;
    }
    
    const sizeStr = String(servingSize).toLowerCase().trim();
    
    // If already in grams, extract and return
    const gramMatch = sizeStr.match(/(\d+\.?\d*)\s*g(?:rams?)?\b/i);
    if (gramMatch) {
        return parseFloat(gramMatch[1]);
    }
    
    // Parse fractions (e.g., "1/2", "3/4")
    function parseFraction(str) {
        const fractionMatch = str.match(/(\d+)\s*\/\s*(\d+)/);
        if (fractionMatch) {
            return parseFloat(fractionMatch[1]) / parseFloat(fractionMatch[2]);
        }
        const wholeMatch = str.match(/(\d+\.?\d*)/);
        return wholeMatch ? parseFloat(wholeMatch[1]) : 1;
    }
    
    const quantity = parseFraction(sizeStr);
    
    // Conversion factors (approximate, for general food items)
    const conversions = {
        // Volume measurements
        'cup': 240,           // 1 cup = 240g (liquid/solid average)
        'cups': 240,
        'fl oz': 30,          // 1 fluid ounce = 30g
        'fluid ounce': 30,
        'fluid ounces': 30,
        'tbsp': 15,           // 1 tablespoon = 15g
        'tablespoon': 15,
        'tablespoons': 15,
        'tsp': 5,             // 1 teaspoon = 5g
        'teaspoon': 5,
        'teaspoons': 5,
        // Weight measurements
        'oz': 28.35,          // 1 ounce = 28.35g
        'ounce': 28.35,
        'ounces': 28.35,
        'lb': 453.6,          // 1 pound = 453.6g
        'pound': 453.6,
        'pounds': 453.6,
        // Common serving descriptions (rough estimates)
        'piece': 50,          // Average piece
        'pieces': 50,
        'each': 50,
        'slice': 30,          // Average slice
        'slices': 30,
        'patty': 100,         // Average patty
        'patties': 100,
        'pat': 5,             // Butter pat
        'pats': 5,
    };
    
    // Try to match unit
    for (const [unit, gramsPerUnit] of Object.entries(conversions)) {
        const unitRegex = new RegExp(`\\b${unit}\\b`, 'i');
        if (unitRegex.test(sizeStr)) {
            return Math.round(quantity * gramsPerUnit * 10) / 10; // Round to 1 decimal
        }
    }
    
    // Special cases
    if (/breast|thigh|wing|drumstick/i.test(sizeStr)) {
        // Poultry parts - rough estimate
        if (/breast/i.test(sizeStr)) return Math.round(quantity * 200 * 10) / 10; // ~200g per breast
        if (/thigh/i.test(sizeStr)) return Math.round(quantity * 100 * 10) / 10;  // ~100g per thigh
        if (/wing/i.test(sizeStr)) return Math.round(quantity * 50 * 10) / 10;    // ~50g per wing
        if (/drumstick/i.test(sizeStr)) return Math.round(quantity * 80 * 10) / 10; // ~80g per drumstick
    }
    
    // If no unit found, return null
    return null;
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    // Set today's date as default
    const today = new Date().toISOString().split('T')[0];
    document.getElementById('datePicker').value = today;
    
    // Set up event listeners
    document.getElementById('loadBtn').addEventListener('click', loadMenu);
    document.getElementById('searchInput').addEventListener('input', handleSearch);
    document.getElementById('showRealFoodOnly').addEventListener('change', handleRealFoodFilter);
    document.getElementById('clearFiltersBtn').addEventListener('click', clearAllFilters);
    
    // Set up nutrition filter listeners
    const nutritionFilterIds = [
        'filterCaloriesMin', 'filterCaloriesMax',
        'filterProteinMin', 'filterFatMax', 'filterCarbsMax',
        'filterFiberMin', 'filterSodiumMax', 'filterCholesterolMax'
    ];
    nutritionFilterIds.forEach(id => {
        document.getElementById(id).addEventListener('input', applyAllFilters);
    });
    
    // Load menu automatically on page load
    loadMenu();
});

// Load menu data from API
async function loadMenu() {
    const datePicker = document.getElementById('datePicker');
    const mealSelect = document.getElementById('mealSelect');
    const courtSelect = document.getElementById('courtSelect');
    const sortSelect = document.getElementById('sortSelect');
    const loadingIndicator = document.getElementById('loadingIndicator');
    const errorMessage = document.getElementById('errorMessage');
    const menuResults = document.getElementById('menuResults');
    const stats = document.getElementById('stats');
    
    // Hide previous results and errors
    menuResults.classList.add('hidden');
    stats.classList.add('hidden');
    errorMessage.classList.add('hidden');
    
    // Show loading indicator
    loadingIndicator.classList.remove('hidden');
    
    try {
        // Build API URL with query parameters
        const date = datePicker.value || new Date().toISOString().split('T')[0];
        const meal = mealSelect.value;
        const court = courtSelect.value;
        const sort = sortSelect.value;
        
        let url = `/api/menu?date=${date}&sort=${sort}`;
        if (meal) url += `&meal=${encodeURIComponent(meal)}`;
        if (court) url += `&court=${encodeURIComponent(court)}`;
        
        const response = await fetch(url);
        const result = await response.json();
        
        if (!result.success) {
            throw new Error(result.error || 'Failed to load menu data');
        }
        
        currentData = result.data || [];
        filteredData = [...currentData];
        
        // Update stats
        updateStats(result);
        
        // Display results
        displayMenuItems(filteredData);
        
        // Show results and stats
        menuResults.classList.remove('hidden');
        stats.classList.remove('hidden');
        
    } catch (error) {
        console.error('Error loading menu:', error);
        errorMessage.textContent = `Error: ${error.message}`;
        errorMessage.classList.remove('hidden');
    } finally {
        loadingIndicator.classList.add('hidden');
    }
}

// Update statistics display
function updateStats(result) {
    document.getElementById('totalItems').textContent = result.count || 0;
    document.getElementById('showingItems').textContent = filteredData.length || 0;
    
    // Calculate average calories
    let totalCalories = 0;
    let itemsWithCalories = 0;
    
    filteredData.forEach(item => {
        const calories = item.Calories_Value;
        if (calories !== null && calories !== undefined) {
            totalCalories += calories;
            itemsWithCalories++;
        }
    });
    
    const avgCalories = itemsWithCalories > 0 
        ? (totalCalories / itemsWithCalories).toFixed(1)
        : 0;
    
    document.getElementById('avgCalories').textContent = avgCalories;
}

// Display menu items
function displayMenuItems(items) {
    const menuList = document.getElementById('menuList');
    
    if (items.length === 0) {
        menuList.innerHTML = '<p style="text-align: center; color: #666; padding: 40px;">No items found matching your criteria.</p>';
        return;
    }
    
    menuList.innerHTML = items.map(item => createMenuItemHTML(item)).join('');
}

// Create HTML for a single menu item
function createMenuItemHTML(item) {
    const caloriesValue = item.Calories_Value !== null && item.Calories_Value !== undefined 
        ? item.Calories_Value 
        : null;
    const servingSize = item['Serving Size'] || 'N/A';
    const calories = formatNutritionValue(item.Calories_Value !== null && item.Calories_Value !== undefined 
        ? item.Calories_Value 
        : item.Calories);
    const protein = formatNutritionValue(item.Protein);
    const fat = formatNutritionValue(item['Total Fat']);
    const carbs = formatNutritionValue(item['Total Carbohydrate']);
    const ratio = formatNutritionValue(item.Protein_Fat_Ratio !== '∞' && item.Protein_Fat_Ratio !== 'N/A' && item.Protein_Fat_Ratio_Value !== null
        ? item.Protein_Fat_Ratio_Value 
        : item.Protein_Fat_Ratio);
    
    // Determine if it's real food
    const isRealFood = isRealFoodItem(item);
    
    // Convert serving size to grams
    const servingSizeGrams = servingSize !== 'N/A' ? convertServingSizeToGrams(servingSize) : null;
    const gramsDisplay = servingSizeGrams !== null ? `<span class="serving-grams">(${servingSizeGrams.toFixed(1)}g)</span>` : '';
    
    return `
        <div class="menu-item" data-item-id="${item.Name}">
            <div class="menu-item-header">
                <div class="menu-item-name">${escapeHtml(item.Name)}</div>
                <div class="menu-item-meta">
                    <span><strong>${item.Court}</strong></span>
                    <span>${item.Meal}</span>
                    ${isRealFood ? '<span class="menu-item-badge">Real Food</span>' : ''}
                </div>
            </div>
            ${servingSize !== 'N/A' ? `
            <div class="menu-item-serving">
                <span class="serving-label">Serving Size:</span>
                <span class="serving-value">${escapeHtml(servingSize)}</span>
                ${gramsDisplay}
            </div>
            ` : ''}
            <div class="menu-item-nutrition">
                <div class="nutrition-item">
                    <div class="nutrition-label">Calories</div>
                    <div class="nutrition-value ${caloriesValue ? 'highlight' : ''}">${calories}</div>
                </div>
                <div class="nutrition-item">
                    <div class="nutrition-label">Protein</div>
                    <div class="nutrition-value">${protein}</div>
                </div>
                <div class="nutrition-item">
                    <div class="nutrition-label">Total Fat</div>
                    <div class="nutrition-value">${fat}</div>
                </div>
                <div class="nutrition-item">
                    <div class="nutrition-label">Carbs</div>
                    <div class="nutrition-value">${carbs}</div>
                </div>
                <div class="nutrition-item">
                    <div class="nutrition-label">Fiber</div>
                    <div class="nutrition-value">${formatNutritionValue(item['Dietary Fiber'])}</div>
                </div>
                ${ratio !== 'N/A' ? `
                <div class="nutrition-item">
                    <div class="nutrition-label">Diet Score</div>
                    <div class="nutrition-value">${ratio}</div>
                </div>
                ` : ''}
            </div>
        </div>
    `;
}

// Check if item is "real food" (not condiment/sauce)
function isRealFoodItem(item) {
    const name = (item.Name || '').toLowerCase();
    const condimentKeywords = [
        'sauce', 'dressing', 'ketchup', 'mustard', 'mayo', 'mayonnaise',
        'syrup', 'butter', 'margarine', 'oil', 'vinegar', 'condiment',
        'topping', 'spread', 'dip', 'relish', 'jelly', 'jam'
    ];
    
    return !condimentKeywords.some(keyword => name.includes(keyword));
}

// Extract numeric value from nutrition field
function getNutritionValue(item, fieldName) {
    const value = item[fieldName];
    if (value === null || value === undefined || value === 'N/A' || value === '') {
        return null;
    }
    if (typeof value === 'number') {
        return value;
    }
    const numMatch = String(value).match(/(\d+\.?\d*)/);
    return numMatch ? parseFloat(numMatch[1]) : null;
}

// Apply all filters (search, real food, and nutrition)
function applyAllFilters() {
    filteredData = [...currentData];
    
    // Apply real food filter
    const showRealFoodOnly = document.getElementById('showRealFoodOnly').checked;
    if (showRealFoodOnly) {
        filteredData = filteredData.filter(isRealFoodItem);
    }
    
    // Apply search filter
    const searchTerm = document.getElementById('searchInput').value.toLowerCase().trim();
    if (searchTerm) {
        filteredData = filteredData.filter(item => {
            const name = (item.Name || '').toLowerCase();
            const court = (item.Court || '').toLowerCase();
            const meal = (item.Meal || '').toLowerCase();
            return name.includes(searchTerm) || 
                   court.includes(searchTerm) || 
                   meal.includes(searchTerm);
        });
    }
    
    // Apply nutrition filters
    const caloriesMin = parseFloat(document.getElementById('filterCaloriesMin').value) || null;
    const caloriesMax = parseFloat(document.getElementById('filterCaloriesMax').value) || null;
    const proteinMin = parseFloat(document.getElementById('filterProteinMin').value) || null;
    const fatMax = parseFloat(document.getElementById('filterFatMax').value) || null;
    const carbsMax = parseFloat(document.getElementById('filterCarbsMax').value) || null;
    const fiberMin = parseFloat(document.getElementById('filterFiberMin').value) || null;
    const sodiumMax = parseFloat(document.getElementById('filterSodiumMax').value) || null;
    const cholesterolMax = parseFloat(document.getElementById('filterCholesterolMax').value) || null;
    
    filteredData = filteredData.filter(item => {
        const calories = item.Calories_Value !== null && item.Calories_Value !== undefined 
            ? item.Calories_Value 
            : getNutritionValue(item, 'Calories');
        const protein = getNutritionValue(item, 'Protein');
        const fat = getNutritionValue(item, 'Total Fat');
        const carbs = getNutritionValue(item, 'Total Carbohydrate');
        const fiber = getNutritionValue(item, 'Dietary Fiber');
        const sodium = getNutritionValue(item, 'Sodium');
        const cholesterol = getNutritionValue(item, 'Cholesterol');
        
        if (caloriesMin !== null && (calories === null || calories < caloriesMin)) return false;
        if (caloriesMax !== null && (calories === null || calories > caloriesMax)) return false;
        if (proteinMin !== null && (protein === null || protein < proteinMin)) return false;
        if (fatMax !== null && (fat === null || fat > fatMax)) return false;
        if (carbsMax !== null && (carbs === null || carbs > carbsMax)) return false;
        if (fiberMin !== null && (fiber === null || fiber < fiberMin)) return false;
        if (sodiumMax !== null && (sodium === null || sodium > sodiumMax)) return false;
        if (cholesterolMax !== null && (cholesterol === null || cholesterol > cholesterolMax)) return false;
        
        return true;
    });
    
    displayMenuItems(filteredData);
    updateStats({ count: currentData.length });
    document.getElementById('showingItems').textContent = filteredData.length;
}

// Handle search input
function handleSearch(event) {
    applyAllFilters();
}

// Handle real food filter
function handleRealFoodFilter(event) {
    applyAllFilters();
}

// Clear all nutrition filters
function clearAllFilters() {
    document.getElementById('filterCaloriesMin').value = '';
    document.getElementById('filterCaloriesMax').value = '';
    document.getElementById('filterProteinMin').value = '';
    document.getElementById('filterFatMax').value = '';
    document.getElementById('filterCarbsMax').value = '';
    document.getElementById('filterFiberMin').value = '';
    document.getElementById('filterSodiumMax').value = '';
    document.getElementById('filterCholesterolMax').value = '';
    document.getElementById('searchInput').value = '';
    document.getElementById('showRealFoodOnly').checked = false;
    
    applyAllFilters();
}

// Escape HTML to prevent XSS
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
