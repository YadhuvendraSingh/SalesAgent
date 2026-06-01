import sqlite3
import os
import csv
import json

DB_NAME = "sales_crm.db"
CSV_BACKUP_DIR = "crm_spreadsheets"

def export_client_crm_to_csv(client_name):
    """
    Reads the entire SQLite database tables for a specific client workspace 
    and exports them as readable local CSV files in crm_spreadsheets/ 
    so the user can immediately open them in Google Sheets or Microsoft Excel.
    """
    os.makedirs(CSV_BACKUP_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Export Leads
    cursor.execute("""
    SELECT id, first_name, last_name, company, job_title, email, 
           linkedin_url, website, industry, company_size, lead_source, date_added, status, notes 
    FROM leads WHERE client_name = ?
    """, (client_name,))
    leads = cursor.fetchall()
    
    leads_file_path = os.path.join(CSV_BACKUP_DIR, f"{client_name.lower().replace(' ', '_')}_leads.csv")
    with open(leads_file_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Lead ID", "First Name", "Last Name", "Company", "Job Title", "Email", "LinkedIn URL", "Website", "Industry", "Employees", "Source", "Date Added", "CRM Status", "BDR Notes"])
        writer.writerows(leads)
        
    # Export Deals
    cursor.execute("""
    SELECT d.id, l.first_name || ' ' || l.last_name, l.company, d.stage, d.proposal_sent_date, d.deal_value, d.notes 
    FROM deals d
    JOIN leads l ON d.lead_id = l.id
    WHERE d.client_name = ?
    """, (client_name,))
    deals = cursor.fetchall()
    
    deals_file_path = os.path.join(CSV_BACKUP_DIR, f"{client_name.lower().replace(' ', '_')}_deals.csv")
    with open(deals_file_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Deal ID", "Lead Name", "Company", "Deal Stage", "Proposal Date", "Deal Value ($)", "AE Deal Notes"])
        writer.writerows(deals)
        
    conn.close()
    return leads_file_path, deals_file_path


def sync_db_to_sheets(client_name, sheet_id, service_account_json):
    """
    Syncs the SQLite CRM leads table directly to a live Google Sheet URL.
    Requires 'gspread' and Google Service Account Credentials.
    If 'gspread' is not installed or credentials are blank, gracefully falls back 
    to exporting CSV backups and returns False.
    """
    # 1. Fallback to CSV if credentials are empty
    if not sheet_id or not service_account_json:
        leads_csv, deals_csv = export_client_crm_to_csv(client_name)
        return False, f"Google Sheet: Disconnected. Created local backup CSV: {leads_csv}"

    # 2. Try loading gspread
    try:
        import gspread
        from oauth2client.service_account import ServiceAccountCredentials
    except ImportError:
        # Graceful fallback on missing libraries
        leads_csv, deals_csv = export_client_crm_to_csv(client_name)
        return False, f"Library 'gspread' not installed. Exported to CSV spreadsheet instead: {leads_csv}"

    try:
        # Load Google Credentials
        if isinstance(service_account_json, str):
            if os.path.exists(service_account_json):
                creds_dict = json.load(open(service_account_json))
            else:
                creds_dict = json.loads(service_account_json)
        else:
            creds_dict = service_account_json

        scopes = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scopes)
        client = gspread.authorize(creds)
        
        # Open sheet
        sheet = client.open_by_key(sheet_id)
        worksheet = sheet.get_worksheet(0) # Get first sheet
        
        # Fetch CRM data from SQLite
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute("""
        SELECT id, first_name, last_name, company, job_title, email, 
               website, industry, company_size, date_added, status, notes 
        FROM leads WHERE client_name = ?
        """, (client_name,))
        leads = cursor.fetchall()
        conn.close()
        
        # Clear sheet and write headers
        worksheet.clear()
        headers = ["ID", "First Name", "Last Name", "Company", "Job Title", "Email", "Website", "Industry", "Employees", "Date Added", "Status", "BDR Notes"]
        worksheet.append_row(headers)
        
        # Write rows
        if leads:
            worksheet.append_rows(leads)
            
        return True, f"Success: Live Google Sheet synchronized successfully! Shared sheet URL: https://docs.google.com/spreadsheets/d/{sheet_id}"
        
    except Exception as e:
        leads_csv, deals_csv = export_client_crm_to_csv(client_name)
        return False, f"Google Sheet Error: {e}. Defaulted to CSV spreadsheet: {leads_csv}"
