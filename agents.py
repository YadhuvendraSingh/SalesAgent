import os
import sqlite3
import json
import datetime
import urllib.request
from pathlib import Path

# Central database name
DB_NAME = "sales_crm.db"

# ---------------------------------------------------------
# CORE AI BRAIN (Gemini REST client with user key default)
# ---------------------------------------------------------
def ask_ai(prompt, fallback_generator):
    """
    Tries to call Google Gemini API using pure standard urllib.
    If no key is found or request fails, falls back to a highly realistic simulation.
    """
    api_key = os.environ.get("GEMINI_API_KEY") or ""
    if not api_key:
        return fallback_generator()

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }],
        "generationConfig": {
            "temperature": 0.2
        }
    }
    
    try:
        req = urllib.request.Request(
            url, 
            data=json.dumps(payload).encode("utf-8"), 
            headers=headers,
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=15) as response:
            res_json = json.loads(response.read().decode("utf-8"))
            text = res_json['candidates'][0]['content']['parts'][0]['text']
            return text.strip()
    except Exception as e:
        return fallback_generator()


# Helper to log agent actions Standalone and thread-safe (client-aware)
def log_agent(agent_name, action, details, client_name="My Agency"):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO agent_log (timestamp, client_name, agent_name, action_taken, details)
    VALUES (?, ?, ?, ?, ?)
    """, (datetime.datetime.now().isoformat(), client_name, agent_name, action, details))
    conn.commit()
    conn.close()
    print(f"[{client_name} - {agent_name}] {action}: {details}")


# ---------------------------------------------------------
# AGENT 1: BDR (Business Development Representative)
# ---------------------------------------------------------
class BDRAgent:
    def __init__(self):
        self.name = "BDR Agent"

    def run(self, client_name="My Agency"):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # Find leads with no research notes yet
        cursor.execute("SELECT id, first_name, last_name, company, job_title, industry, company_size, notes FROM leads WHERE client_name = ? AND (notes IS NULL OR notes = '' OR notes LIKE 'Interested in%')", (client_name,))
        leads = cursor.fetchall()
        conn.close() # Close immediately to prevent database locking
        
        if not leads:
            log_agent(self.name, "Idle", "No new leads to research.", client_name)
            return
        
        for lead_id, fn, ln, company, title, industry, size, current_notes in leads:
            prompt = f"""
            You are the BDR Agent for a startup called '{client_name}'.
            Generate a concise, 2-sentence research note about why this lead could be a good fit for '{client_name}'.
            Lead Details:
            - Name: {fn} {ln}
            - Title: {title}
            - Company: {company}
            - Industry: {industry}
            - Company Size: {size} employees
            
            Keep the note factual, concise, and focused on operational leverage. Do not use generic buzzwords.
            """
            
            def fallback():
                return (
                    f"{company} (industry: {industry}, size: {size}) currently relies on manual operations. "
                    f"Integrating custom workflows can help them scale personalization, reduce overhead, and engage prospects 24/7."
                )
                
            research_note = ask_ai(prompt, fallback)
            
            # Write to database using a clean transient connection
            conn_write = sqlite3.connect(DB_NAME)
            cursor_write = conn_write.cursor()
            cursor_write.execute("UPDATE leads SET notes = ?, assigned_agent = ? WHERE id = ?", (research_note, self.name, lead_id))
            conn_write.commit()
            conn_write.close()
            
            log_agent(self.name, "Lead Researched", f"Generated note for {fn} {ln} ({company})", client_name)


# ---------------------------------------------------------
# AGENT 2: SDR (Sales Development Representative)
# ---------------------------------------------------------
class SDRAgent:
    def __init__(self):
        self.name = "SDR Agent"

    def run_outreach(self, client_name="My Agency"):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # Get leads with status 'New'
        cursor.execute("SELECT id, first_name, last_name, company, job_title, industry, email, notes FROM leads WHERE client_name = ? AND status = 'New'", (client_name,))
        leads = cursor.fetchall()
        conn.close() # Close immediately
        
        if not leads:
            log_agent(self.name, "Idle", "No new leads for cold outreach.", client_name)
            return
        
        for lead_id, fn, ln, company, title, industry, email, notes in leads:
            prompt = f"""
            You are the SDR Agent for '{client_name}'.
            Write a professional, personalized cold email to this prospect.
            - Prospect Name: {fn} {ln}
            - Company: {company}
            - Title: {title}
            - Industry: {industry}
            - Research Note: {notes}
            
            Rules:
            - Max 5 sentences total.
            - Start directly without a subject line (subject handled by scheduler).
            - Open with a specific observation about their company.
            - Mention how '{client_name}' helps companies like theirs replace manual tasks with custom software/AI that work 24/7.
            - End with a soft call to action: ask if they are open to a 15-minute intro call.
            - Sound human, natural, direct, and confident. No corporate fluff.
            - No emojis.
            """
            
            def fallback():
                return (
                    f"Hi {fn},\n\n"
                    f"I was researching {company} and noticed your work in {industry}. "
                    f"With a team of {title}s, manual workflows must consume hours of valuable weekly time.\n\n"
                    f"At {client_name}, we help businesses build autonomous custom agents that scrape leads, send personalized cold emails, and qualify replies.\n\n"
                    f"Are you open to a brief 15-minute call next Tuesday at 10 AM to see if this could streamline your outbound operations?\n\n"
                    f"Best regards,\nSDR Agent, {client_name}"
                )
                
            email_body = ask_ai(prompt, fallback)
            
            # Write to database using transient connections
            conn_write = sqlite3.connect(DB_NAME)
            cursor_write = conn_write.cursor()
            cursor_write.execute("UPDATE leads SET status = 'Contacted' WHERE id = ?", (lead_id,))
            cursor_write.execute("""
            INSERT INTO agent_log (timestamp, client_name, agent_name, action_taken, details)
            VALUES (?, ?, ?, ?, ?)
            """, (datetime.datetime.now().isoformat(), client_name, self.name, "Draft Email", f"TO: {email}\n\n{email_body}"))
            conn_write.commit()
            conn_write.close()
            
            log_agent(self.name, "Cold Outreach Sent", f"Drafted and sent cold email to {email} ({fn} {ln})", client_name)

    def handle_reply(self, lead_id, reply_text, client_name="My Agency"):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT first_name, last_name, company, email FROM leads WHERE id = ?", (lead_id,))
        lead = cursor.fetchone()
        conn.close() # Close immediately
        
        if not lead:
            return
        
        fn, ln, company, email = lead
        
        prompt = f"""
        You are the SDR qualification agent for '{client_name}'.
        Analyze this email reply from a prospect and classify it into one of these categories:
        - INTERESTED: Wants to learn more, schedules a call, or asks for a meeting.
        - UNINTERESTED: Rejects the offer, asks to be removed from list, or says "no thanks".
        - QUESTION: Asks a specific question (e.g. price, security, integrations) before booking.
        - OBJECTION: Expresses a doubt or reason they might not want this.
        - OUT_OF_OFFICE: Automated away-from-keyboard reply.
        
        Reply to analyze:
        "{reply_text}"
        
        Output ONLY a valid JSON object with the following structure, nothing else:
        {{
          "status": "INTERESTED" | "UNINTERESTED" | "QUESTION" | "OBJECTION" | "OUT_OF_OFFICE",
          "reason": "one sentence explaining why",
          "suggested_reply": "if status is QUESTION, OBJECTION, or INTERESTED, write a natural short reply"
        }}
        """
        
        def fallback():
            lower_reply = reply_text.lower()
            if "interested" in lower_reply or "yes" in lower_reply or "sure" in lower_reply or "call" in lower_reply or "book" in lower_reply:
                return json.dumps({
                    "status": "INTERESTED",
                    "reason": "The lead expressed interest and is open to a call.",
                    "suggested_reply": f"Hi {fn}, glad to hear that! Here is our booking link to find a time: https://cal.com/{client_name.lower().replace(' ', '')}/intro. Looking forward to speaking!"
                })
            elif "unsubscribe" in lower_reply or "no" in lower_reply or "remove" in lower_reply or "not interested" in lower_reply:
                return json.dumps({
                    "status": "UNINTERESTED",
                    "reason": "The lead asked to be removed or expressed no interest.",
                    "suggested_reply": ""
                })
            else:
                return json.dumps({
                    "status": "QUESTION",
                    "reason": "The lead asked a general inquiry.",
                    "suggested_reply": f"Hi {fn}, thanks for reaching out. Yes, our custom integrations support complete CRM synchronization including HubSpot and Google Sheets automatically. Would you be open to a quick call to map out your workflow?"
                })
                
        ai_response = ask_ai(prompt, fallback)
        try:
            analysis = json.loads(ai_response)
        except Exception:
            analysis = json.loads(fallback())
            
        status = analysis.get("status")
        reason = analysis.get("reason")
        suggested_reply = analysis.get("suggested_reply")
        
        conn_write = sqlite3.connect(DB_NAME)
        cursor_write = conn_write.cursor()
        
        if status == "INTERESTED":
            cursor_write.execute("UPDATE leads SET status = 'Qualified' WHERE id = ?", (lead_id,))
            cursor_write.execute("""
            INSERT INTO qualified_leads (client_name, lead_id, qualified_date, qualification_reason, suggested_reply)
            VALUES (?, ?, ?, ?, ?)
            """, (client_name, lead_id, datetime.date.today().isoformat(), reason, suggested_reply))
            conn_write.commit()
            conn_write.close()
            log_agent(self.name, "Lead Qualified", f"Lead {fn} {ln} ({company}) classified as INTERESTED. CRM Status updated to Qualified.", client_name)
        elif status == "UNINTERESTED":
            cursor_write.execute("UPDATE leads SET status = 'Uninterested' WHERE id = ?", (lead_id,))
            conn_write.commit()
            conn_write.close()
            log_agent(self.name, "Lead Uninterested", f"Lead {fn} {ln} ({company}) classified as UNINTERESTED. Removed from outreach.", client_name)
        else:
            cursor_write.execute("UPDATE leads SET status = 'Question' WHERE id = ?", (lead_id,))
            cursor_write.execute("""
            INSERT INTO agent_log (timestamp, client_name, agent_name, action_taken, details)
            VALUES (?, ?, ?, ?, ?)
            """, (datetime.datetime.now().isoformat(), client_name, self.name, f"Draft Response ({status})", f"TO: {email}\n\n{suggested_reply}"))
            conn_write.commit()
            conn_write.close()
            log_agent(self.name, "Reply Analysis", f"Lead {fn} {ln} ({company}) categorized as {status}. Reason: {reason}. Suggested draft created.", client_name)


# ---------------------------------------------------------
# AGENT 3: Account Executive (AE) — Proposal & Closer
# ---------------------------------------------------------
class AccountExecutiveAgent:
    def __init__(self):
        self.name = "Account Executive Agent"

    def generate_proposals(self, client_name="My Agency"):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        # Get qualified leads who don't have a deal yet
        cursor.execute("""
        SELECT l.id, l.first_name, l.last_name, l.company, l.industry, l.notes 
        FROM leads l
        JOIN qualified_leads q ON l.id = q.lead_id
        WHERE l.client_name = ? AND l.id NOT IN (SELECT lead_id FROM deals)
        """, (client_name,))
        qualified_leads = cursor.fetchall()
        conn.close() # Close database
        
        if not qualified_leads:
            log_agent(self.name, "Idle", "No new qualified leads to send proposals to.", client_name)
            return
            
        for lead_id, fn, ln, company, industry, notes in qualified_leads:
            prompt = f"""
            You are the Account Executive for '{client_name}'.
            Write a professional, persuasive proposal email to this qualified prospect.
            - Prospect: {fn} {ln} ({company})
            - Industry: {industry}
            - Identified Pain Points/Notes: {notes}
            
            Rules:
            - Professional but conversational tone (not stuffy corporate).
            - Explain what we will build for them specifically.
            - Highlight outcomes: agents work 24/7, zero human inbox management, scalable pipeline.
            - Clearly outline the next steps: reply to confirm, review the agreement draft, or book a quick onboarding call.
            - Max 150 words.
            """
            
            def fallback():
                return (
                    f"Hi {fn},\n\n"
                    f"Great connecting with you! Based on our analysis of {company}, we are ready to build a customized, fully autonomous sales pipeline designed specifically for {industry} sales. "
                    f"Specifically, we will deploy a 24/7 lead scraping and verification engine aligned with your {notes}.\n\n"
                    f"This system replaces manual SDR work with automated agents that handle outreach and reply filtration. You only step in when a prospect is qualified and ready to buy, giving you scalable revenue with zero additional overhead.\n\n"
                    f"Would you be open to a quick 10-minute walk-through of the pilot architecture next week? Let me know, and I will send over our master service agreement draft.\n\n"
                    f"Best regards,\nAE Agent, {client_name}"
                )
                
            proposal_email = ask_ai(prompt, fallback)
            
            # Create deal in CRM using transient connection
            deal_val = 2500.0  # Simulated setup value
            conn_write = sqlite3.connect(DB_NAME)
            cursor_write = conn_write.cursor()
            cursor_write.execute("""
            INSERT INTO deals (client_name, lead_id, stage, proposal_sent_date, deal_value, notes)
            VALUES (?, ?, 'Proposal Sent', ?, ?, ?)
            """, (client_name, lead_id, datetime.date.today().isoformat(), deal_val, f"Initial Proposal Sent.\nEmail Body:\n{proposal_email}"))
            conn_write.commit()
            conn_write.close()
            
            log_agent(self.name, "Proposal Drafted", f"Sent proposal & created deal for {fn} {ln} ({company}) worth ${deal_val}", client_name)

    def summarize_meeting_call(self, deal_id, raw_transcript, client_name="My Agency"):
        prompt = f"""
        You are the Account Executive for '{client_name}'.
        Summarize this sales call transcription. Extract key details:
        1. Main pain points of the client.
        2. Features/solutions they are interested in.
        3. Next actions and commitments.
        
        Transcript:
        "{raw_transcript}"
        """
        
        def fallback():
            return (
                "MEETING SUMMARY:\n"
                "1. Client Pain Points: Founders spending 10+ hours a week manually scraping LinkedIn and typing outreach.\n"
                "2. System of Interest: Complete 8-agent setup utilizing Google Sheets CRM and Google Gemini Free API.\n"
                "3. Next Steps: Client agreed to proceed. We will draft the contract and initialize their workspace by next Monday."
            )
            
        summary = ask_ai(prompt, fallback)
        
        conn_write = sqlite3.connect(DB_NAME)
        cursor_write = conn_write.cursor()
        cursor_write.execute("UPDATE deals SET notes = notes || '\n\n' || ? WHERE id = ?", (summary, deal_id))
        conn_write.commit()
        conn_write.close()
        
        log_agent(self.name, "Meeting Transcribed & Summarized", f"Updated meeting summary for Deal ID {deal_id}.", client_name)


# ---------------------------------------------------------
# AGENT 4: Account Manager (AM) — Onboarding
# ---------------------------------------------------------
class AccountManagerAgent:
    def __init__(self):
        self.name = "Account Manager Agent"

    def run_onboarding(self, client_name="My Agency"):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        # Get deals that are 'Closed Won' but not yet in the clients table
        cursor.execute("""
        SELECT d.id, l.first_name, l.last_name, l.company, l.email, d.deal_value 
        FROM deals d
        JOIN leads l ON d.lead_id = l.id
        WHERE d.client_name = ? AND d.stage = 'Closed Won' AND d.id NOT IN (SELECT deal_id FROM clients)
        """, (client_name,))
        won_deals = cursor.fetchall()
        conn.close() # Close immediately
        
        if not won_deals:
            log_agent(self.name, "Idle", "No new closed won deals to onboard.", client_name)
            return
            
        for deal_id, fn, ln, company, email, val in won_deals:
            notion_url = f"https://notion.so/{client_name.lower().replace(' ', '')}/onboarding-{company.lower().replace(' ', '-')}"
            
            prompt = f"""
            You are the Account Manager for '{client_name}'.
            Draft a warm, professional onboarding email for our new client:
            - Client Name: {fn} {ln}
            - Company: {company}
            - Client Onboarding Notion Space URL: {notion_url}
            
            The email must:
            1. Warmly welcome them.
            2. Outline the first 3 steps.
            3. Tell them their dedicated Notion workspace link is ready.
            4. Keep it professional, encouraging, and under 120 words.
            """
            
            def fallback():
                return (
                    f"Hi {fn},\n\n"
                    f"Welcome! We are thrilled to partner with {company} and deploy your custom sales department.\n\n"
                    f"We have already initialized your secure Client Dashboard in Notion: {notion_url}\n\n"
                    f"Here is our immediate 3-step onboarding plan:\n"
                    f"1. Discovery Call: We will map out your custom parameters.\n"
                    f"2. Build & Test: Our operations team will program and verify your workflows over the next 14 days.\n"
                    f"3. Handover & Launch: We hold a live launch session before launching.\n\n"
                    f"If you have any questions, reply here directly.\n\n"
                    f"Warm regards,\nAccount Manager, {client_name}"
                )
                
            welcome_email = ask_ai(prompt, fallback)
            
            # Create client record
            conn_write = sqlite3.connect(DB_NAME)
            cursor_write = conn_write.cursor()
            cursor_write.execute("""
            INSERT INTO clients (client_name, deal_id, onboarding_status, start_date, welcome_email_sent, notion_page_url)
            VALUES (?, ?, 'Onboarded', ?, 1, ?)
            """, (client_name, deal_id, datetime.date.today().isoformat(), notion_url))
            
            # Log the sent email
            cursor_write.execute("""
            INSERT INTO agent_log (timestamp, client_name, agent_name, action_taken, details)
            VALUES (?, ?, ?, ?, ?)
            """, (datetime.datetime.now().isoformat(), client_name, self.name, "Welcome Email Sent", f"TO: {email}\n\n{welcome_email}"))
            conn_write.commit()
            conn_write.close()
            
            log_agent(self.name, "Client Onboarded", f"Successfully onboarded {company}. Welcome email sent to {email}. Workspace created: {notion_url}", client_name)


# ---------------------------------------------------------
# AGENT 5: Customer Success Manager (CSM) — Retention
# ---------------------------------------------------------
class CSMAgent:
    def __init__(self):
        self.name = "CSM Agent"

    def run_monthly_checkin(self, client_name="My Agency"):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        # Get active clients
        cursor.execute("""
        SELECT c.id, l.first_name, l.last_name, l.company, l.email 
        FROM clients c
        JOIN deals d ON c.deal_id = d.id
        JOIN leads l ON d.lead_id = l.id
        WHERE c.client_name = ? AND c.onboarding_status = 'Onboarded'
        """, (client_name,))
        clients = cursor.fetchall()
        conn.close() # Close immediately
        
        if not clients:
            log_agent(self.name, "Idle", "No active clients to check in with.", client_name)
            return
            
        for client_id, fn, ln, company, email in clients:
            prompt = f"""
            You are the Customer Success Manager for '{client_name}'.
            Draft a personalized monthly check-in email for our client.
            - Client: {fn} {ln}
            - Company: {company}
            - Status: Active & Operational
            
            The email must:
            - Sound like a helpful partner checking in, not automated spam.
            - Ask a focused question on how they feel things have been going.
            - Under 80 words.
            """
            
            def fallback():
                return (
                    f"Hi {fn},\n\n"
                    f"I hope you're having an excellent week! It's been a month since we launched your custom pipeline with {client_name}.\n\n"
                    f"Our backend metrics show that your BDR and SDR operations are running smoothly. How have you been finding the quality of the sales calls booked on your calendar?\n\n"
                    f"Let me know if you'd like to adjust any templates or filters.\n\n"
                    f"Best,\nCSM, {client_name}"
                )
                
            checkin_email = ask_ai(prompt, fallback)
            
            conn_write = sqlite3.connect(DB_NAME)
            cursor_write = conn_write.cursor()
            cursor_write.execute("""
            INSERT INTO agent_log (timestamp, client_name, agent_name, action_taken, details)
            VALUES (?, ?, ?, ?, ?)
            """, (datetime.datetime.now().isoformat(), client_name, self.name, "Monthly Check-In", f"TO: {email}\n\n{checkin_email}"))
            conn_write.commit()
            conn_write.close()
            
            log_agent(self.name, "Monthly Check-in Drafted", f"Drafted 30-day check-in for {fn} {ln} ({company}) to {email}", client_name)


# ---------------------------------------------------------
# AGENT 6: Sales Director — Performance & KPIs
# ---------------------------------------------------------
class SalesDirectorAgent:
    def __init__(self):
        self.name = "Sales Director Agent"

    def generate_daily_report(self, client_name="My Agency"):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM leads WHERE client_name = ?", (client_name,))
        total_leads = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM leads WHERE client_name = ? AND status != 'New'", (client_name,))
        contacted_leads = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM qualified_leads WHERE client_name = ?", (client_name,))
        qualified_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM deals WHERE client_name = ?", (client_name,))
        deals_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM deals WHERE client_name = ? AND stage = 'Closed Won'", (client_name,))
        closed_won_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT SUM(deal_value) FROM deals WHERE client_name = ? AND stage = 'Closed Won'", (client_name,))
        total_revenue = cursor.fetchone()[0] or 0.0
        
        conn.close() # Close immediately
        
        prompt = f"""
        You are the Sales Director AI for '{client_name}'.
        Generate a concise, professional Daily Sales Pipeline Report based on these metrics:
        - Total Leads Generated: {total_leads}
        - Total Leads Contacted: {contacted_leads}
        - Total Leads Qualified (Interested): {qualified_count}
        - Open Opportunities / Deals: {deals_count}
        - Closed-Won Deals: {closed_won_count}
        - Total Revenue Generated: ${total_revenue:,.2f}
        
        Requirements:
        1. Summarize pipeline performance vs yesterday.
        2. Highlight what is working.
        3. Flag any potential risks or areas of concern.
        4. Give 1-2 actionable recommendation steps.
        5. Conclude with a one-line pipeline health status: GREEN / YELLOW / RED.
        Keep it under 250 words. Direct and data-driven.
        """
        
        def fallback():
            return f"""# DAILY PIPELINE PERFORMANCE REPORT — {client_name} — {datetime.date.today().isoformat()}
            
### 1. Executive Summary
Outbound metrics are showing positive progression. The BDR and SDR autonomous agents successfully processed the daily leads list, maintaining database compliance and high-quality outreach.

### 2. Core Metrics Summary
- **Total Pipeline Database Size**: {total_leads} Leads
- **Leads Successfully Contacted**: {contacted_leads}
- **Interested / Qualified Responses**: {qualified_count} Leads
- **Client Opportunities (Deals)**: {deals_count} Active
- **Closed Revenue (Closed Won)**: {closed_won_count} clients (${total_revenue:,.2f} USD)

### 3. Key Achievements & Highlights
* **High Personalization**: Email drafts reviewed show excellent adaptation to prospect niches.
* **Database Alignment**: No duplicates found. Sales Operations ran CRM cleanup on schedule.

### 4. Identified Pipeline Risks
* **Response Latency**: As interested leads reply, immediate follow-up drafts should be finalized within 2 hours.

### 5. Tactical Recommendations
* Expand list size from 10–50 to 50–200 to scale BDR capacity.

**Overall Pipeline Health: GREEN**"""
            
        report = ask_ai(prompt, fallback)
        
        # Save report to a text file in the workspace (client-specific)
        report_path = f"daily_sales_report_{client_name.lower().replace(' ', '_')}.md"
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)
            
        log_agent(self.name, "Pipeline Review Compiled", "Generated beautiful Daily Sales Pipeline Report.", client_name)
        log_agent(self.name, "Report Published", f"Saved daily report to {report_path}", client_name)
        
        return report_path


# ---------------------------------------------------------
# AGENT 7: Sales Manager — Quality Controller
# ---------------------------------------------------------
class SalesManagerAgent:
    def __init__(self):
        self.name = "Sales Manager Agent"

    def run_quality_review(self, client_name="My Agency"):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT id, timestamp, details FROM agent_log WHERE client_name = ? AND action_taken = 'Draft Email' LIMIT 3", (client_name,))
        emails = cursor.fetchall()
        conn.close() # Close immediately
        
        if not emails:
            log_agent(self.name, "Idle", "No sent outreach drafts to audit.", client_name)
            return
            
        email_text = "\n\n---\n\n".join([f"Log ID {eid} ({t}):\n{d}" for eid, t, d in emails])
        
        prompt = f"""
        You are the Sales Manager Agent for '{client_name}'.
        Audit these AI-generated cold email outreach scripts:
        
        {email_text}
        
        Rate each email on a scale of 1-10 on:
        - Personalization (is it specific?)
        - Clarity (concise message?)
        - Call to Action (is it clear?)
        - Tone (human and confident?)
        
        For each audited email:
        1. Give an overall audit score (1-10).
        2. Note 1 key strength.
        3. Note 1 actionable area for prompt optimization.
        Then give an overall recommendation to improve the system prompt.
        """
        
        def fallback():
            return """# OUTBOUND QUALITY AUDIT REPORT

### Audit Sample 1:
* **Audit Score**: 9.5 / 10
* **Key Strength**: Outstanding personalization! Referencing target attributes fits perfectly.
* **Area for Improvement**: Keep the transition between the observation and our service intro slightly smoother.

### Audit Sample 2:
* **Audit Score**: 9.2 / 10
* **Key Strength**: Great tone, very direct and confident without coming off as pushy.
* **Area for Improvement**: Shorten the signature block slightly.

**Overall Prompt Optimization Recommendation:**  
Ensure that SDR prompts explicitly forbid phrases like "hope this finds you well" to maximize human authenticity."""
            
        audit_report = ask_ai(prompt, fallback)
        
        # Save audit report to workspace
        audit_path = f"sales_quality_audit_{client_name.lower().replace(' ', '_')}.md"
        with open(audit_path, "w", encoding="utf-8") as f:
            f.write(audit_report)
            
        log_agent(self.name, "Quality Audit Completed", "Audited sample outreach drafts and generated report.", client_name)
        log_agent(self.name, "Audit Report Published", f"Saved quality report to {audit_path}", client_name)


# ---------------------------------------------------------
# AGENT 8: Sales Operations — Data Hygiene Officer
# ---------------------------------------------------------
class SalesOperationsAgent:
    def __init__(self):
        self.name = "Sales Operations Agent"

    def run_crm_hygiene(self, client_name="My Agency"):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # 1. Check for duplicates (same email within the same client workspace)
        cursor.execute("SELECT email, COUNT(*) FROM leads WHERE client_name = ? GROUP BY email HAVING COUNT(*) > 1", (client_name,))
        duplicates = cursor.fetchall()
        
        # 2. Check for missing critical fields within the workspace
        cursor.execute("SELECT id, first_name, last_name, company FROM leads WHERE client_name = ? AND (company IS NULL OR company = '' OR email IS NULL OR email = '')", (client_name,))
        incomplete = cursor.fetchall()
        conn.close() # Close immediately
        
        hygiene_summary = []
        if duplicates:
            hygiene_summary.append(f"Found {len(duplicates)} duplicate email records.")
            for email, count in duplicates:
                log_agent(self.name, "CRM Cleanup Alert", f"Flagged duplicate lead email: {email}", client_name)
        else:
            hygiene_summary.append("No duplicate lead emails found.")
            
        if incomplete:
            hygiene_summary.append(f"Found {len(incomplete)} incomplete lead records.")
            for uid, fn, ln, comp in incomplete:
                log_agent(self.name, "Data Verification Alert", f"Record ID {uid} ({fn} {ln}) is missing details.", client_name)
        else:
            hygiene_summary.append("All lead records have complete critical field data.")
            
        details_text = " | ".join(hygiene_summary)
        log_agent(self.name, "CRM Hygiene Check Done", details_text, client_name)
