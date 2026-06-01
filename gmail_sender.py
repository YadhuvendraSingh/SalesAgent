import smtplib
import os
import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import ssl

DRAFTS_DIR = "drafts"

def send_email(sender_email, app_password, recipient_email, subject, body, simulation=True):
    """
    Sends an email using standard SMTP.
    If simulation=True (or credentials are blank), it saves the email draft locally to the drafts/ folder.
    This is extremely safe and prevents accidental outreach spam.
    """
    os.makedirs(DRAFTS_DIR, exist_ok=True)
    
    # Check if credentials are valid; if not, force simulation mode
    if not sender_email or not app_password or "@" not in sender_email:
        simulation = True

    if simulation:
        filename = f"draft_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_{recipient_email.replace('@', '_').replace('.', '_')}.txt"
        file_path = os.path.join(DRAFTS_DIR, filename)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(f"SENDER: {sender_email or 'simulation@unfeelable.ai'}\n")
            f.write(f"RECIPIENT: {recipient_email}\n")
            f.write(f"SUBJECT: {subject}\n")
            f.write("-" * 50 + "\n")
            f.write(body)
        return True, f"SIMULATION: Email draft successfully written to {file_path}"
        
    try:
        # Create standard email payload
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = recipient_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain'))
        
        # Connect to Gmail SMTP
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
            server.login(sender_email, app_password)
            server.sendmail(sender_email, recipient_email, msg.as_string())
            
        return True, f"Success: Real email successfully sent to {recipient_email} from {sender_email}"
        
    except Exception as e:
        # Fallback to drafting on error
        filename = f"failed_draft_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_{recipient_email.replace('@', '_').replace('.', '_')}.txt"
        file_path = os.path.join(DRAFTS_DIR, filename)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(f"SENDER: {sender_email}\n")
            f.write(f"RECIPIENT: {recipient_email}\n")
            f.write(f"SUBJECT: {subject}\n")
            f.write(f"ERROR: {e}\n")
            f.write("-" * 50 + "\n")
            f.write(body)
        return False, f"SMTP Error: {e}. Draft saved to local emergency fallback: {file_path}"
