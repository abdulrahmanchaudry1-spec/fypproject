# Wholesale Price Feature Update

## Overview
This update adds wholesale pricing functionality to the POS system, allowing products to have separate wholesale prices for both pack and single units.

## Changes Made

### 1. Database Model Updates (`src/models/__init__.py`)
- Added `wholesale_price_pack` column (Float, NOT NULL, DEFAULT 0.0)
- Added `wholesale_price_single` column (Float, NOT NULL, DEFAULT 0.0)
- Updated `update_prices()` method to calculate wholesale single prices based on pack size

### 2. UI Updates (`src/views/inventory_view.py`)

#### Add/Edit Product Dialog
- Added "Wholesale Price/Pack (RS)" input field
- Added "Wholesale Price/Single (RS)" input field (auto-calculated)
- Updated layout to accommodate new fields
- Updated price calculation logic to handle wholesale prices

#### Inventory Table
- Added "Wholesale Price/Pack (RS)" column
- Added "Wholesale Price/Single (RS)" column
- Updated table headers and column count (now 21 columns)
- Updated data display methods to show wholesale prices

### 3. Price Calculation Logic
- Wholesale single price is automatically calculated as: `wholesale_price_pack / pack_size`
- When pack size changes, wholesale single price is recalculated
- Manual editing of wholesale single price is supported

## Database Migration

### Running the Migration
Before using the new wholesale price features, run the migration script:

```bash
python migration_add_wholesale_prices.py
```

The migration script will:
- Check if wholesale price columns already exist
- Add missing columns with appropriate defaults
- Handle both new installations and existing databases

### Migration Features
- Safe to run multiple times (checks for existing columns)
- Supports both SQLite and MySQL databases
- Provides clear feedback on migration progress
- Uses environment variable `DATABASE_URL` or defaults to `sqlite:///pos_system.db`

## Usage

### Adding/Editing Products
1. Open the Add/Edit Product dialog
2. Fill in the regular purchase and sale prices
3. Enter the wholesale price for packs
4. The wholesale price for singles will be automatically calculated
5. You can manually override the wholesale single price if needed

### Viewing Wholesale Prices
- Wholesale prices are displayed in the inventory table
- Both pack and single wholesale prices are shown
- Prices are formatted with "RS" prefix and 2 decimal places

## Technical Details

### Database Schema
```sql
ALTER TABLE products 
ADD COLUMN wholesale_price_pack FLOAT NOT NULL DEFAULT 0.0,
ADD COLUMN wholesale_price_single FLOAT NOT NULL DEFAULT 0.0;
```

### Model Methods
- `update_prices()`: Calculates single prices from pack prices
- `calculate_profit()`: Calculates profit based on sale and purchase prices

### UI Components
- New input fields in AddEditProductDialog
- Updated inventory table with wholesale price columns
- Automatic price calculation and validation

## Backward Compatibility
- Existing products will have wholesale prices set to 0.0 by default
- All existing functionality remains unchanged
- No data loss occurs during migration

## Testing
After implementing these changes:
1. Run the migration script
2. Test adding new products with wholesale prices
3. Test editing existing products
4. Verify wholesale prices display correctly in the inventory table
5. Test price calculations with different pack sizes

## Future Enhancements
Potential future improvements:
- Bulk wholesale price updates
- Wholesale price history tracking
- Wholesale-specific reports
- Customer-specific wholesale pricing
- Wholesale order management 