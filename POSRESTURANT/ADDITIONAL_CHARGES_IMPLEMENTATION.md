# Additional Charges Column Implementation

## Overview
This implementation adds an `additional_charges` column to the `sales` table in the MySQL database. The column is automatically added when the application starts if it doesn't already exist.

## Changes Made

### 1. Model Update (`src/models/__init__.py`)
- Added `additional_charges = Column(Float, nullable=False, default=0.0)` to the `Sale` model
- Column is positioned after `delivery_fee` and before `price_type` for logical grouping

### 2. Automatic Migration (`src/models/__init__.py`)
- Added column existence check in the `initialize_database()` function
- Automatically adds the column if it doesn't exist when the app starts
- Uses MySQL `ALTER TABLE` command to add the column with proper constraints

### 3. Standalone Migration Script (`migration_add_additional_charges.py`)
- Created a standalone migration script for manual execution
- Includes proper error handling and logging
- Verifies the migration was successful
- Can be run independently: `python migration_add_additional_charges.py`

## Column Specifications
- **Name**: `additional_charges`
- **Type**: `FLOAT`
- **Nullable**: `NOT NULL`
- **Default Value**: `0.0`
- **Comment**: "Additional charges/surcharges"
- **Purpose**: Store additional charges or surcharges for sales transactions

## Usage
The `additional_charges` column is now available in the `Sale` model and can be used in the application:

```python
# Create a new sale with additional charges
sale = Sale(
    total_amount=100.0,
    additional_charges=5.0,  # Additional charges/surcharges
    payment_method='cash',
    cashier_id=1
)

# Access the additional charges
print(f"Additional charges: {sale.additional_charges}")
```

## Database Schema
The column is added to the `sales` table with the following SQL:
```sql
ALTER TABLE sales 
ADD COLUMN additional_charges FLOAT NOT NULL DEFAULT 0.0 
COMMENT 'Additional charges/surcharges'
```

## Automatic Migration
When the application starts:
1. The `initialize_database()` function is called
2. It checks if the `sales` table exists
3. It inspects the table columns to see if `additional_charges` exists
4. If the column doesn't exist, it automatically adds it
5. The process is seamless and requires no manual intervention

## Testing
The implementation has been tested to ensure:
- ✅ Column exists in the database
- ✅ Sale model has the additional_charges attribute
- ✅ Database queries work with the new column
- ✅ Sale objects can be created with additional_charges values

## Files Modified
1. `src/models/__init__.py` - Added column to Sale model and automatic migration
2. `migration_add_additional_charges.py` - Standalone migration script (optional)

## Compatibility
- Compatible with existing MySQL database
- No impact on existing sales records (default value 0.0)
- Backward compatible with existing code
- Works with the existing POS system architecture
