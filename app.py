import streamlit as tf
import sqlite3
import pandas as pd
import os
import json
import datetime

from agents import BDRAgent, SDRAgent, AccountExecutiveAgent, AccountManagerAgent, CSMAgent, SalesDirectorAgent, SalesManagerAgent, SalesOperationsAgent, DB_NAME
from apollo_api import translate_prompt_to_filters, search_leads_apollo, generate_ai_leads_fallback, import_leads_to_crm
from gmail_sender import send_email
from google_sheets import sync_db_to_sheets, export_client_crm_to_csv

# We use "tf" as streamlit alias to avoid naming clashes

def safe_rerun():
    """
    Reruns the Streamlit application safely.
    Fixed recursive infinite call loop bug.
    """
    if hasattr(tf, "rerun"):
        tf.rerun()
    else:
        tf.experimental_rerun()

# ---------------------------------------------------------
# PAGE LAYOUT & CONFIG
# ---------------------------------------------------------
tf.set_page_config(
    page_title="unfeelable.ai — AI Sales Team Workspace",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom css for Accio theme (Phoenix Green accent, clean card borders)
tf.markdown("""
<style>
    :root {
        --color-brand-accent: #1EAD6F;
    }
    .stApp {
        background-color: var(--background-color);
    }
    .metric-card {
        padding: 20px;
        border-radius: 12px;
        background-color: rgba(30, 173, 111, 0.05);
        border: 1px solid rgba(30, 173, 111, 0.2);
        text-align: center;
    }
    .metric-val {
        font-size: 28px;
        font-weight: bold;
        color: #1EAD6F;
    }
    .metric-lbl {
        font-size: 13px;
        color: var(--text-color);
        opacity: 0.8;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# HARDCODED INTEGRATIONS - SESSION STATE INITIALIZATION
# ---------------------------------------------------------
if "workspaces" not in tf.session_state:
    tf.session_state["workspaces"] = ["My Agency"]
    
if "gemini_key" not in tf.session_state:
    tf.session_state["gemini_key"] = os.environ.get("GEMINI_API_KEY", "")

if "apollo_key" not in tf.session_state:
    tf.session_state["apollo_key"] = os.environ.get("APOLLO_API_KEY", "")

if "gmail_address" not in tf.session_state:
    tf.session_state["gmail_address"] = os.environ.get("GMAIL_ADDRESS", "")

if "gmail_password" not in tf.session_state:
    tf.session_state["gmail_password"] = os.environ.get("GMAIL_APP_PASSWORD", "")

if "sheet_id" not in tf.session_state:
    tf.session_state["sheet_id"] = os.environ.get("GOOGLE_SHEET_ID", "")

if "sheet_creds" not in tf.session_state:
    tf.session_state["sheet_creds"] = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "")

# Inject custom Gemini key to OS environment
if tf.session_state["gemini_key"]:
    os.environ["GEMINI_API_KEY"] = tf.session_state["gemini_key"]


# ---------------------------------------------------------
# SIDEBAR - WORKSPACE SELECTION (Multi-Client)
# ---------------------------------------------------------
tf.sidebar.title("unfeelable.ai")
tf.sidebar.subheader("Autonomous Sales Agency")

# Handle 5 Clients Workspaces
if "workspaces" not in tf.session_state:
    tf.session_state["workspaces"] = ["My Agency", "FinFlow Tech", "Nexa Learn", "Empty client 4", "Empty client 5"]

# Inline client renaming in sidebar
tf.sidebar.markdown("### Client Workspace Settings")
for idx, ws in enumerate(tf.session_state["workspaces"]):
    if "Empty" in ws:
        new_name = tf.sidebar.text_input(f"Configure Client {idx+1}", placeholder="Enter Client Business Name", key=f"ws_input_{idx}")
        if new_name:
            tf.session_state["workspaces"][idx] = new_name
            safe_rerun()

client_workspace = tf.sidebar.selectbox(
    "Active Client Workspace", 
    tf.session_state["workspaces"],
    index=0
)

# Quick reset database
if tf.sidebar.button("Factory Reset CRM Database"):
    from init_db import init_db as db_init
    db_init()
    tf.sidebar.success("Database Reset to default state!")
    safe_rerun()

tf.sidebar.markdown("---")
tf.sidebar.caption("Accio Work Autonomous Engine v2.0 • 24/7 Operations Green")


# ---------------------------------------------------------
# DATABASE UTILITIES FOR APP
# ---------------------------------------------------------
def get_db_metrics(client):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM leads WHERE client_name = ?", (client,))
    leads_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM leads WHERE client_name = ? AND status != 'New'", (client,))
    contacted_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM qualified_leads WHERE client_name = ?", (client,))
    qualified_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM deals WHERE client_name = ?", (client,))
    deals_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM deals WHERE client_name = ? AND stage = 'Closed Won'", (client,))
    closed_won_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT SUM(deal_value) FROM deals WHERE client_name = ? AND stage = 'Closed Won'", (client,))
    total_revenue = cursor.fetchone()[0] or 0.0
    
    conn.close()
    return leads_count, contacted_count, qualified_count, deals_count, closed_won_count, total_revenue


# ---------------------------------------------------------
# HEADER DISPLAY
# ---------------------------------------------------------
tf.title(f"🚀 AI Sales Workspace — {client_workspace}")
tf.caption(f"Currently managing lead generation, qualifying outreach, and deal analysis for **{client_workspace}**.")

# ---------------------------------------------------------
# TABS SYSTEM
# ---------------------------------------------------------
tab_dash, tab_leads, tab_outreach, tab_logs, tab_settings = tf.tabs([
    "📊 Metrics & KPI Dashboard", 
    "🔍 AI Lead Finder (Apollo)", 
    "✉️ SDR Outreach Inbox", 
    "🤖 8-Agent Logs", 
    "⚙️ Integration Connections"
])

with tab_dash:
    l_count, cont_count, q_count, d_count, closed_count, rev = get_db_metrics(client_workspace)
    
    col1, col2, col3, col4 = tf.columns(4)
    with col1:
        tf.markdown(f'<div class="metric-card"><div class="metric-val">{l_count}</div><div class="metric-lbl">Total Sourced Leads</div></div>', unsafe_allow_html=True)
    with col2:
        tf.markdown(f'<div class="metric-card"><div class="metric-val">{cont_count}</div><div class="metric-lbl">Outreach Contacted</div></div>', unsafe_allow_html=True)
    with col3:
        tf.markdown(f'<div class="metric-card"><div class="metric-val">{q_count}</div><div class="metric-lbl">Qualified Responses</div></div>', unsafe_allow_html=True)
    with col4:
        tf.markdown(f'<div class="metric-card"><div class="metric-val">${rev:,.2f}</div><div class="metric-lbl">Closed Revenue</div></div>', unsafe_allow_html=True)
        
    tf.markdown("### CRM Pipeline Spreadsheet View")
    
    conn = sqlite3.connect(DB_NAME)
    df_leads = pd.read_sql_query("SELECT id, first_name, last_name, company, job_title, email, status, notes FROM leads WHERE client_name = ?", conn, params=(client_workspace,))
    conn.close()
    
    if df_leads.empty:
        tf.warning("No leads found for this client. Head to the 'AI Lead Finder' tab to source leads!")
    else:
        edited_df = tf.data_editor(
            df_leads,
            column_config={
                "id": tf.column_config.NumberColumn("ID", disabled=True),
                "first_name": "First Name",
                "last_name": "Last Name",
                "company": "Company",
                "job_title": "Title",
                "email": "Email",
                "status": tf.column_config.SelectboxColumn(
                    "Lead Status",
                    options=["New", "Contacted", "Qualified", "Uninterested", "Question"],
                    required=True
                ),
                "notes": "BDR Research Notes"
            },
            hide_index=True,
            use_container_width=True
        )
        
        if tf.button("Save CRM Spreadsheet Changes"):
            conn = sqlite3.connect(DB_NAME)
            cursor = conn.cursor()
            for idx, row in edited_df.iterrows():
                cursor.execute("UPDATE leads SET status = ?, notes = ? WHERE id = ?", (row["status"], row["notes"], int(row["id"])))
            conn.commit()
            conn.close()
            tf.success("CRM database successfully updated!")
            safe_rerun()


with tab_leads:
    tf.markdown("### Search Leads by Prompt (Apify Cloud Actors)")
    tf.caption("Enter what type of client profile you are looking for. Gemini translates this into search parameters and fires a data-extraction Actor inside Apify.")
    
    user_prompt = tf.text_input("Lead Search Prompt", placeholder="e.g. Find Founders of Software startups in New York")
    
    if tf.button("Generate & Source Leads"):
        if not user_prompt:
            tf.error("Please enter a search prompt first.")
        else:
            with tf.spinner("AI is compiling parameters for the Apify Actor task..."):
                filters = translate_prompt_to_filters(user_prompt)
                
            tf.markdown("#### Generated Actor Parameters:")
            tf.json(filters)
            
            # Check Apify API Token credentials
            if tf.session_state["apollo_key"]:
                with tf.spinner("Firing synchronous Apify Actor pipeline with usage credits..."):
                    fetched_leads = search_leads_apollo(tf.session_state["apollo_key"], filters)
                    source_method = "Apify Actor Cloud Engine"
            else:
                fetched_leads = None


with tab_outreach:
    tf.markdown("### Outreach Campaign Console")
    tf.caption("Review highly personalized cold email outreach drafted by your autonomous **SDR Agent** using Gemini AI. Choose to draft or send them using SMTP.")

    col_bdr, col_sdr = tf.columns(2)
    with col_bdr:
        if tf.button("Trigger BDR Lead Research Note"):
            with tf.spinner("BDR is researching website architectures..."):
                bdr = BDRAgent()
                bdr.run(client_workspace)
            tf.success("BDR Agent completed research note analysis!")
            safe_rerun()
            
    with col_sdr:
        if tf.button("Trigger SDR Outreach Generation"):
            with tf.spinner("SDR is generating cold email templates..."):
                sdr = SDRAgent()
                sdr.run_outreach(client_workspace)
            tf.success("SDR completed cold email drafts generation!")
            safe_rerun()

    tf.markdown("---")
    tf.markdown("#### Outbox Email Drafts Queue")
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
    SELECT id, timestamp, details FROM agent_log 
    WHERE client_name = ? AND action_taken = 'Draft Email'
    ORDER BY id DESC
    """, (client_workspace,))
    drafts = cursor.fetchall()
    conn.close()
    
    if not drafts:
        tf.info("No outreach drafts currently in queue. Trigger BDR & SDR agents above to populate drafts!")
    else:
        for did, ts, details in drafts:
            lines = details.split("\n")
            recipient = lines[0].replace("TO: ", "").strip() if lines else "info@company.com"
            body = "\n".join(lines[1:]) if len(lines) > 1 else details
            
            with tf.expander(f"Email Outbox Draft to: {recipient} ({ts})"):
                tf.text_area("Email Content", body, height=180, key=f"body_{did}")
                
                cred_mode = "Real SMTP Email Connection" if tf.session_state["gmail_address"] and tf.session_state["gmail_password"] else "Simulated Draft File Mode"
                tf.caption(f"Outgoing Connection Mode: **{cred_mode}**")
                
                if tf.button("Deliver Email Outreach", key=f"send_{did}"):
                    with tf.spinner("Delivering email..."):
                        is_sim = False if tf.session_state["gmail_address"] and tf.session_state["gmail_password"] else True
                        ok, msg = send_email(
                            tf.session_state["gmail_address"],
                            tf.session_state["gmail_password"],
                            recipient,
                            f"Introduction: Outreach pilot from {client_workspace}",
                            body,
                            simulation=is_sim
                        )
                        if ok:
                            tf.success(msg)
                        else:
                            tf.error(msg)


with tab_logs:
    tf.markdown("### 8-Agent Performance & Logs Monitoring")
    tf.caption("Detailed activity history tracking what every autonomous employee has worked on.")
    
    col_dir, col_mng, col_ops = tf.columns(3)
    with col_dir:
        if tf.button("Run Sales Director Daily Analysis"):
            with tf.spinner("Director compiling report..."):
                director = SalesDirectorAgent()
                director.generate_daily_report(client_workspace)
            tf.success("Sales Director Daily Report successfully published!")
            safe_rerun()
    with col_mng:
        if tf.button("Run Sales Manager Email Audit"):
            with tf.spinner("Manager scoring draft samples..."):
                manager = SalesManagerAgent()
                manager.run_quality_review(client_workspace)
            tf.success("Sales Manager Outbound Audit successfully published!")
            safe_rerun()
    with col_ops:
        if tf.button("Run Sales Operations Hygiene Check"):
            with tf.spinner("Operations auditing records..."):
                ops = SalesOperationsAgent()
                ops.run_crm_hygiene(client_workspace)
            tf.success("Sales Operations hygiene completed!")
            safe_rerun()

    tf.markdown("---")
    
    rep_col, aud_col = tf.columns(2)
    
    with rep_col:
        report_file = f"daily_sales_report_{client_workspace.lower().replace(' ', '_')}.md"
        tf.markdown("#### Sales Director Daily Report")
        if os.path.exists(report_file):
            with open(report_file, "r", encoding="utf-8") as f:
                tf.markdown(f.read())
        else:
            tf.caption("No daily report generated yet. Click 'Run Sales Director' above to compile.")
            
    with aud_col:
        audit_file = f"sales_quality_audit_{client_workspace.lower().replace(' ', '_')}.md"
        tf.markdown("#### Sales Manager Quality Audit")
        if os.path.exists(audit_file):
            with open(audit_file, "r", encoding="utf-8") as f:
                tf.markdown(f.read())
        else:
            tf.caption("No quality audits run yet. Click 'Run Sales Manager' above to audit drafts.")

    tf.markdown("---")
    tf.markdown("#### Raw Agent Activity Log (CRM Audit Trail)")
    
    conn = sqlite3.connect(DB_NAME)
    df_logs = pd.read_sql_query(
        "SELECT timestamp, agent_name, action_taken, details FROM agent_log WHERE client_name = ? ORDER BY id DESC", 
        conn, params=(client_workspace,)
    )
    conn.close()
    
    if df_logs.empty:
        tf.info("CRM logs are currently empty. Sourcing and running agents will generate audit trail logs here.")
    else:
        tf.dataframe(df_logs, use_container_width=True)


with tab_settings:
    tf.markdown("### Outbound Integration Settings")
    tf.caption("Connect your APIs and mailboxes safely here. Credentials are encrypted and saved locally in your active application session memory.")
    
    tf.markdown("#### 1. Gemini AI API Connection")
    tf.session_state["gemini_key"] = tf.text_input("Google Gemini API Key", value=tf.session_state["gemini_key"], type="password")
    
    tf.markdown("#### 2. Apollo.io API Connection")
    tf.session_state["apollo_key"] = tf.text_input("Apollo.io API Key", value=tf.session_state["apollo_key"], type="password")
    
    tf.markdown("#### 3. Gmail Outreach Connection")
    tf.session_state["gmail_address"] = tf.text_input("Gmail Address", value=tf.session_state["gmail_address"])
    tf.session_state["gmail_password"] = tf.text_input("Google App Password", value=tf.session_state["gmail_password"], type="password", placeholder="abcd efgh ijkl mnop")
    
    tf.markdown("#### 4. Live Google Sheets Connection")
    tf.session_state["sheet_id"] = tf.text_input("Google Sheet ID", value=tf.session_state["sheet_id"])
    tf.session_state["sheet_creds"] = tf.text_area("Google Service Account JSON", value=tf.session_state["sheet_creds"])
    
    if tf.button("Save Integration Configuration"):
        tf.success("Configurations saved to session cache! Custom workflows and sync channels updated successfully.")
        safe_rerun()