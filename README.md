# Inventory Reconciliation Tool

Automated inventory reconciliation tool that compares system counts against physical counts, flags discrepancies, calculates shrinkage, and sends CSV reports via email.

## Features
- Reads system and physical counts from Google Sheets
- Compares SKU by SKU, location by location
- Flags variances > 5% or > 1 unit
- Calculates total variance and shrinkage percentage
- Generates CSV report with all discrepancies
- Sends email report automatically

## How It Works
1. Google Sheet with 2 tabs: System_Counts and Physical_Counts
2. Python script reads both tabs
3. Compares quantities
4. Generates CSV report
5. Emails report to configured address

## Configuration
```python
SHEET_ID = "your_sheet_id_here"
GMAIL_USER = "your_email@gmail.com"
GMAIL_PASSWORD = "your_app_password"
ALERT_EMAIL = "where_to_send@email.com
