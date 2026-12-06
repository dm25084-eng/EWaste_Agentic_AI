import os, smtplib
from email.message import EmailMessage
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from database.db import connect

ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/".env")

class EmailService:
    def __init__(self):
        self.sender=os.getenv("GMAIL_SENDER","").strip()
        self.password=os.getenv("GMAIL_APP_PASSWORD","").replace(" ","").strip()
        self.default_recipient=os.getenv("ALERT_RECIPIENT","").strip()
    def configured(self): return bool(self.sender and self.password)
    def send(self,subject,body,recipient=None):
        recipient=(recipient or self.default_recipient).strip()
        if not self.configured(): return self._log(recipient,subject,"NOT CONFIGURED","Gmail settings missing from .env")
        if not recipient: return self._log(recipient,subject,"FAILED","No recipient configured")
        msg=EmailMessage(); msg["From"]=self.sender; msg["To"]=recipient; msg["Subject"]=subject; msg.set_content(body)
        try:
            with smtplib.SMTP("smtp.gmail.com",587,timeout=25) as smtp:
                smtp.ehlo(); smtp.starttls(); smtp.ehlo(); smtp.login(self.sender,self.password); smtp.send_message(msg)
            return self._log(recipient,subject,"SENT","")
        except Exception as exc:
            return self._log(recipient,subject,"FAILED",str(exc))
    @staticmethod
    def _log(recipient,subject,status,error):
        with connect() as con:
            con.execute("INSERT INTO email_log(recipient,subject,status,error,created_at) VALUES(?,?,?,?,?)",
                        (recipient,subject,status,error,datetime.now().isoformat(timespec="seconds")))
        return {"status":status,"error":error,"recipient":recipient}
