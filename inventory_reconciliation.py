#!/usr/bin/env python3
"""
Inventory Reconciliation Tool
Compares System_Counts vs Physical_Counts from Google Sheets
Sends 1 CSV report via email then stops
"""

import urllib.request
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
import os
import csv
import io

# ============ CONFIGURATION ============

SHEET_ID = "1SHUByQ7uWqmRqiGBiqMh0gBRVrkdaqwgmSWEs8Ym51M"

# Credentials loaded from environment or config file
try:
    from config import GMAIL_USER, GMAIL_PASSWORD, ALERT_EMAIL
except ImportError:
    # Fallback to environment variables
    GMAIL_USER = os.environ.get('GMAIL_USER')
    GMAIL_PASSWORD = os.environ.get('GMAIL_PASSWORD')
    ALERT_EMAIL = os.environ.get('ALERT_EMAIL')

if not all([GMAIL_USER, GMAIL_PASSWORD, ALERT_EMAIL]):
    print("ERROR: Missing credentials!")
    print("\nCreate config.py with:")
    print("GMAIL_USER = 'your_email@gmail.com'")
    print("GMAIL_PASSWORD = 'your_app_password'")
    print("ALERT_EMAIL = 'recipient@email.com'")
    print("\nOr set environment variables:")
    print("GMAIL_USER, GMAIL_PASSWORD, ALERT_EMAIL")
    exit(1)

# ============ READ GOOGLE SHEET ============

def read_sheet(sheet_name):
    try:
        url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&sheet={sheet_name}"
        headers = {'User-Agent': 'Mozilla/5.0'}
        req = urllib.request.Request(url, headers=headers)
        response = urllib.request.urlopen(req)
        data = response.read().decode('utf-8')
        
        lines = data.strip().split('\n')
        result = []
        for line in lines:
            parts = []
            current = ''
            in_quotes = False
            for char in line:
                if char == '"' and not in_quotes:
                    in_quotes = True
                elif char == '"' and in_quotes:
                    in_quotes = False
                elif char == ',' and not in_quotes:
                    parts.append(current.strip())
                    current = ''
                else:
                    current += char
            parts.append(current.strip())
            result.append(parts)
        return result
    except Exception as e:
        print(f"Error reading {sheet_name}: {e}")
        return None

# ============ SEND EMAIL WITH ATTACHMENT ============

def send_email_with_attachment(subject, body, filename, file_data):
    try:
        msg = MIMEMultipart()
        msg['From'] = GMAIL_USER
        msg['To'] = ALERT_EMAIL
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain'))
        
        part = MIMEBase('application', 'octet-stream')
        part.set_payload(file_data)
        encoders.encode_base64(part)
        part.add_header('Content-Disposition', f'attachment; filename={filename}')
        msg.attach(part)
        
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(GMAIL_USER, GMAIL_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"Email failed: {e}")
        return False

# ============ GENERATE CSV ============

def generate_csv(discrepancies, total_system_qty, total_physical_qty, total_variance, shrinkage):
    output = io.StringIO()
    writer = csv.writer(output)
    
    writer.writerow(['INVENTORY RECONCILIATION REPORT'])
    writer.writerow([f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'])
    writer.writerow([])
    
    writer.writerow(['SUMMARY'])
    writer.writerow(['Total System Qty', 'Total Physical Qty', 'Total Variance', 'Shrinkage %'])
    writer.writerow([
        f'{total_system_qty:,.0f}',
        f'{total_physical_qty:,.0f}',
        f'{total_variance:+,.0f}',
        f'{shrinkage:+.1f}%'
    ])
    writer.writerow([])
    
    writer.writerow(['DISCREPANCIES'])
    writer.writerow(['SKU', 'Location', 'System_Qty', 'Physical_Qty', 'Variance', 'Variance_%'])
    for d in discrepancies:
        writer.writerow([
            d['sku'],
            d['location'],
            f'{d["system"]:.0f}',
            f'{d["physical"]:.0f}',
            f'{d["variance"]:+.0f}',
            f'{d["percent"]:+.1f}%'
        ])
    
    return output.getvalue()

# ============ MAIN ============

def run_reconciliation():
    print("\n" + "="*70)
    print("  INVENTORY RECONCILIATION TOOL")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*70 + "\n")
    
    print("Reading from Google Sheets...")
    system_data = read_sheet("System_Counts")
    physical_data = read_sheet("Physical_Counts")
    
    if not system_data or not physical_data:
        print("Missing data. Check tabs: System_Counts, Physical_Counts")
        return
    
    system_rows = system_data[1:]
    physical_rows = physical_data[1:]
    
    print(f"System Counts: {len(system_rows)} SKUs")
    print(f"Physical Counts: {len(physical_rows)} SKUs\n")
    
    physical_map = {}
    for row in physical_rows:
        if len(row) >= 3:
            key = row[0] + "|" + row[1]
            try:
                physical_map[key] = float(row[2]) if row[2] else 0
            except:
                physical_map[key] = 0
    
    discrepancies = []
    total_system_qty = 0
    total_physical_qty = 0
    
    print("Comparing counts...\n")
    
    for row in system_rows:
        if len(row) < 3:
            continue
        
        sku = row[0]
        location = row[1]
        try:
            system_qty = float(row[2]) if row[2] else 0
        except:
            system_qty = 0
        
        key = sku + "|" + location
        physical_qty = physical_map.get(key, 0)
        
        total_system_qty += system_qty
        total_physical_qty += physical_qty
        
        variance = physical_qty - system_qty
        variance_percent = (variance / system_qty * 100) if system_qty != 0 else 0
        
        if abs(variance_percent) > 5 or abs(variance) > 1:
            discrepancies.append({
                'sku': sku,
                'location': location,
                'system': system_qty,
                'physical': physical_qty,
                'variance': variance,
                'percent': round(variance_percent, 1)
            })
    
    total_variance = total_physical_qty - total_system_qty
    shrinkage = (total_variance / total_system_qty * 100) if total_system_qty != 0 else 0
    
    print("="*70)
    print("SUMMARY")
    print("="*70)
    print(f"Total System Qty:    {total_system_qty:,.0f}")
    print(f"Total Physical Qty:  {total_physical_qty:,.0f}")
    print(f"Total Variance:      {total_variance:+,.0f}")
    print(f"Shrinkage %:         {shrinkage:+.1f}%")
    print(f"Discrepancies Found: {len(discrepancies)}")
    print("="*70 + "\n")
    
    csv_data = generate_csv(discrepancies, total_system_qty, total_physical_qty, total_variance, shrinkage)
    filename = f"inventory_report_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
    
    body = f"""
INVENTORY RECONCILIATION REPORT
================================

📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

📊 Summary:
- Total System Qty: {total_system_qty:,.0f}
- Total Physical Qty: {total_physical_qty:,.0f}
- Total Variance: {total_variance:+,.0f}
- Shrinkage %: {shrinkage:+.1f}%
- Discrepancies Found: {len(discrepancies)}

📎 Attached: {filename}
"""
    
    print("Sending email with CSV attachment...")
    success = send_email_with_attachment(
        f"Inventory Report: {len(discrepancies)} discrepancies found",
        body,
        filename,
        csv_data.encode('utf-8')
    )
    
    if success:
        print("Email sent successfully!")
    else:
        print("Email failed to send")
    
    print("\n✅ Done. Script will now stop.")

# ============ RUN ONCE AND STOP ============

if __name__ == "__main__":
    run_reconciliation()
