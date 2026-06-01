import sqlite3
import os
import datetime

DB_NAME = "sales_crm.db"

def init_db():
    # Remove existing database to ensure a clean slate
    if os.path.exists(DB_NAME):
        os.remove(DB_NAME)
        print(f"Removed existing database: {DB_NAME}")

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # 1. LEADS table (Added client_name to support 5 clients)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS leads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT DEFAULT 'My Agency', -- Tracks which client this lead belongs to
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        company TEXT NOT NULL,
        job_title TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        linkedin_url TEXT,
        website TEXT,
        industry TEXT,
        company_size TEXT,
        lead_source TEXT,
        date_added TEXT,
        status TEXT DEFAULT 'New', -- New, Contacted, Qualified, Uninterested, Question
        assigned_agent TEXT,
        notes TEXT
    )
    """)

    # 2. QUALIFIED LEADS table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS qualified_leads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT DEFAULT 'My Agency',
        lead_id INTEGER,
        qualified_date TEXT,
        qualification_reason TEXT,
        suggested_reply TEXT,
        FOREIGN KEY (lead_id) REFERENCES leads (id)
    )
    """)

    # 3. CALLS table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS calls (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT DEFAULT 'My Agency',
        lead_id INTEGER,
        booking_date TEXT,
        call_date TEXT,
        transcript TEXT,
        summary TEXT,
        FOREIGN KEY (lead_id) REFERENCES leads (id)
    )
    """)

    # 4. DEALS table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS deals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT DEFAULT 'My Agency',
        lead_id INTEGER,
        stage TEXT DEFAULT 'Proposal Sent', -- Proposal Sent, Negotiating, Closed Won, Closed Lost
        proposal_sent_date TEXT,
        deal_value REAL,
        notes TEXT,
        FOREIGN KEY (lead_id) REFERENCES leads (id)
    )
    """)

    # 5. CLIENTS table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT DEFAULT 'My Agency',
        deal_id INTEGER,
        onboarding_status TEXT DEFAULT 'In Progress', -- In Progress, Onboarded
        start_date TEXT,
        welcome_email_sent INTEGER DEFAULT 0, -- 0 = No, 1 = Yes
        notion_page_url TEXT,
        FOREIGN KEY (deal_id) REFERENCES deals (id)
    )
    """)

    # 6. AGENT LOG table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS agent_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT DEFAULT 'My Agency',
        timestamp TEXT,
        agent_name TEXT,
        action_taken TEXT,
        details TEXT
    )
    """)

    # Populate with some high-quality sample leads distributed across clients
    sample_leads = [
        # Leads for Client: My Agency
        (
            "My Agency", "Sarah", "Chen", "Apex Retail Solutions", "Head of Sales", 
            "sarah.chen@apexretail.com", "https://linkedin.com/in/sarahchen-sales", "https://apexretail.com",
            "E-commerce & Retail Tech", "100-250", "Apollo Outbound", datetime.date.today().isoformat(), "New", "BDR Agent",
            "High outbound volume, looking to scale cold outreach personalization."
        ),
        (
            "My Agency", "Michael", "O'Connor", "BuildStrong Construction Co.", "Managing Director", 
            "moconnor@buildstrong.co.uk", "https://linkedin.com/in/moconnor-bs", "https://buildstrong.co.uk",
            "Construction & Real Estate", "50-100", "Organic Search", datetime.date.today().isoformat(), "New", "BDR Agent",
            "Traditional business wanting to try digital client booking systems."
        ),
        # Leads for Client: Nexa Learn
        (
            "Nexa Learn", "Amara", "Onyeka", "Nexa Learn", "Chief Operating Officer", 
            "amara@nexalearn.edu", "https://linkedin.com/in/amara-nexa", "https://nexalearn.edu",
            "EdTech & E-Learning", "10-20", "Apollo Outbound", datetime.date.today().isoformat(), "New", "BDR Agent",
            "Small startup with zero dedicated sales hires."
        ),
        # Leads for Client: FinFlow Tech
        (
            "FinFlow Tech", "Yadhu", "Nandan", "FinFlow Technologies", "Founder & CEO", 
            "yadhu@finflow.io", "https://linkedin.com/in/yadhu-nandan", "https://finflow.io",
            "Fintech SaaS", "15-50", "Apollo Outbound", datetime.date.today().isoformat(), "New", "BDR Agent",
            "Interested in reducing churn and automating customer onboarding."
        )
    ]

    cursor.executemany("""
    INSERT INTO leads (
        client_name, first_name, last_name, company, job_title, 
        email, linkedin_url, website, industry, 
        company_size, lead_source, date_added, status, assigned_agent, notes
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, sample_leads)

    conn.commit()
    
    # Verify records
    cursor.execute("SELECT COUNT(*) FROM leads")
    count = cursor.fetchone()[0]
    print(f"Database initialized successfully. Added {count} sample leads across multiple workspaces.")
    
    conn.close()

if __name__ == "__main__":
    init_db()
