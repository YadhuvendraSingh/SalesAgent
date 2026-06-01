import os
import sqlite3
import time
import subprocess
from init_db import init_db, DB_NAME
from agents import (
    BDRAgent, SDRAgent, AccountExecutiveAgent, 
    AccountManagerAgent, CSMAgent, SalesDirectorAgent, 
    SalesManagerAgent, SalesOperationsAgent, log_agent
)

def print_banner(title):
    print("\n" + "=" * 80)
    print(f" {title.upper()} ".center(80, "="))
    print("=" * 80 + "\n")

def run_simulation_pipeline():
    print_banner("1. INITIALIZING CRM DATABASE")
    init_db()
    
    # Instantiate all 8 autonomous employees
    bdr = BDRAgent()
    sdr = SDRAgent()
    ae = AccountExecutiveAgent()
    am = AccountManagerAgent()
    csm = CSMAgent()
    director = SalesDirectorAgent()
    manager = SalesManagerAgent()
    ops = SalesOperationsAgent()
    
    time.sleep(1)

    print_banner("2. RUNNING BDR AGENT (Lead Research & Sourcing)")
    print("BDR Agent scans the database for new leads, researches each company, and inserts customized research notes...\n")
    bdr.run()
    
    time.sleep(1)

    print_banner("3. RUNNING SDR AGENT (Cold Email Outreach Drafts)")
    print("SDR Agent pulls 'New' leads, utilizes Gemini AI to write highly personalized cold outreach, and queue drafts...\n")
    sdr.run_outreach()
    
    time.sleep(1)

    print_banner("4. SIMULATING INCOMING LEAD REPLIES")
    print("We will simulate three different prospective replies to demonstrate the SDR's intelligent classification system:\n")
    
    replies = [
        # Lead 1: Yadhu Nandan (Interested)
        (1, "Hi SDR team, this sounds extremely interesting. I've been spending hours trying to qualify leads manually. Send me your booking link, I'd love to schedule a call for next week."),
        # Lead 2: Sarah Chen (Question)
        (2, "Interesting idea. I'm a bit concerned about spam filters. Does your outbound system warm up domains, and can it integrate with HubSpot? Let me know."),
        # Lead 3: Michael O'Connor (Uninterested)
        (3, "Please unsubscribe me from your emails. We are a traditional builder and have no need for AI sales.")
    ]
    
    for lead_id, reply_text in replies:
        print(f"--- Simulating reply from Lead ID {lead_id} ---")
        print(f"Reply: \"{reply_text}\"\n")
        sdr.handle_reply(lead_id, reply_text)
        print("-" * 50)
        time.sleep(1)

    print_banner("5. RUNNING AE AGENT (Customized Business Proposal)")
    print("AE Agent detects Lead #1 is 'Qualified' (INTERESTED) and automatically drafts a tailored Business Proposal email...\n")
    ae.generate_proposals()
    
    time.sleep(1)

    print_banner("6. SIMULATING COMPLETED MEETING CALL & REVENUE CLOSE")
    print("Simulating a transcribed discovery Zoom call with Yadhu Nandan. The AE summaries the transcript and marks the Deal as CLOSED WON!\n")
    
    # We simulate completing a Calendly call with Yadhu Nandan (Lead #1)
    mock_transcript = """
    Yadhu: Hey guys, thanks for hopping on.
    AE Agent: Glad to connect, Yadhu! Based on your fintech SaaS, tell me about your biggest bottleneck.
    Yadhu: Honestly, finding qualified leads and emailing them. I spend 20 hours a week on this. I need a BDR agent and an SDR agent setup.
    AE Agent: We can deploy exactly that on a local SQLite or Google Sheets CRM, fully powered by Gemini Flash so it costs you $0 in subscriptions.
    Yadhu: That sounds incredible. I am ready to close. Let's do the standard setup package.
    AE Agent: Awesome! We will draft the contract and begin onboarding.
    """
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM deals WHERE lead_id = 1")
    deal = cursor.fetchone()
    conn.close() # Close immediately!
    
    if deal:
        deal_id = deal[0]
        # AE Summarizes meeting
        ae.summarize_meeting_call(deal_id, mock_transcript)
        
        # Simulate contract signed -> Mark deal as CLOSED WON using a fresh connection
        conn_write = sqlite3.connect(DB_NAME)
        cursor_write = conn_write.cursor()
        cursor_write.execute("UPDATE deals SET stage = 'Closed Won', deal_value = 2500.0 WHERE id = ?", (deal_id,))
        conn_write.commit()
        conn_write.close()
        
        log_agent("Operations", "Contract Signed", f"Deal ID {deal_id} (FinFlow Technologies) updated to Closed Won. Received payment of $2,500.00 USD.")
    
    time.sleep(1)

    print_banner("7. RUNNING ACCOUNT MANAGER AGENT (Client Onboarding)")
    print("Account Manager detects the Closed-Won Deal. Automatically creates a Notion page space and drafts a welcome onboarding guide...\n")
    am.run_onboarding()
    
    time.sleep(1)

    print_banner("8. RUNNING CSM AGENT (Customer Retention & Success)")
    print("CSM Agent triggers 30-day customer success check-ins, drafts surveys, and scans for upsell markers...\n")
    csm.run_monthly_checkin()
    
    time.sleep(1)

    print_banner("9. RUNNING SALES OPERATIONS AGENT (CRM Data Hygiene)")
    print("Sales Ops runs clean-up sweeps to find missing attributes, flag duplicates, and archive inactive records...\n")
    ops.run_crm_hygiene()
    
    time.sleep(1)

    print_banner("10. RUNNING SALES MANAGER AGENT (Quality Control Audit)")
    print("Sales Manager randomly pulls a sample of generated emails and audits them (1-10) to optimize system prompts...\n")
    manager.run_quality_review()
    
    time.sleep(1)

    print_banner("11. RUNNING SALES DIRECTOR AGENT (KPI & Performance Summary)")
    print("Sales Director reviews overall database stats, aggregates KPIs, and publishes the executive Daily report...\n")
    report_file = director.generate_daily_report()
    
    print("\n" + "=" * 80)
    print(" SIMULATION COMPLETE! ".center(80, "*"))
    print("=" * 80)
    print(f"\nAll 8 agents completed their tasks successfully.")
    print("The following deliverables were written to your workspace:")
    print(f"1. Executive Pipeline Report: [{report_file}]({report_file})")
    print("2. Quality & Audit Report: [sales_quality_audit.md](sales_quality_audit.md)")
    print("3. Central CRM Database: [sales_crm.db](sales_crm.db)\n")

if __name__ == "__main__":
    run_simulation_pipeline()
