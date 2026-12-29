"""
JobMailer Studio – SMTP mailer with Message-ID tracking and thread-aware replies.
"""

import os
import smtplib
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, formatdate, make_msgid


class SmtpMailer:
    SMTP_HOST = "smtp.gmail.com"
    SMTP_PORT = 465

    def __init__(self, email: str, app_password: str, sender_name: str = ""):
        self.email = email
        self.app_password = app_password
        self.sender_name = sender_name

    def validate(self) -> tuple[bool, str]:
        try:
            with smtplib.SMTP_SSL(self.SMTP_HOST, self.SMTP_PORT, timeout=15) as srv:
                srv.login(self.email, self.app_password)
            return True, "SMTP credentials valid."
        except smtplib.SMTPAuthenticationError:
            return False, "Authentication failed. Check your App Password."
        except Exception as exc:
            return False, str(exc)

    def send(
        self,
        to_email: str,
        subject: str,
        body: str,
        resume_path: str = "",
        in_reply_to: str = "",
        references: str = "",
    ) -> str:
        msg = MIMEMultipart()
        msg_id = make_msgid(domain="gmail.com")
        msg["Message-ID"] = msg_id
        msg["From"] = formataddr((self.sender_name, self.email)) if self.sender_name else self.email
        msg["To"] = to_email
        msg["Subject"] = subject
        msg["Date"] = formatdate(localtime=True)

        if in_reply_to:
            msg["In-Reply-To"] = in_reply_to
            msg["References"] = references if references else in_reply_to

        msg.attach(MIMEText(body, "plain", "utf-8"))

        if resume_path and os.path.isfile(resume_path):
            with open(resume_path, "rb") as fh:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(fh.read())
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition",
                f'attachment; filename="{os.path.basename(resume_path)}"',
            )
            msg.attach(part)

        with smtplib.SMTP_SSL(self.SMTP_HOST, self.SMTP_PORT, timeout=30) as srv:
            srv.login(self.email, self.app_password)
            srv.send_message(msg)

        return msg_id
