"""Email delivery for finished reports (plain SMTP, no third-party SDK)."""
from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.core.logging import get_logger

logger = get_logger(__name__)


class EmailDeliveryError(RuntimeError):
    pass


class EmailDeliveryService:
    def __init__(
        self,
        *,
        host: str,
        port: int,
        username: str,
        password: str,
        use_tls: bool,
        from_email: str,
    ) -> None:
        if not host:
            raise EmailDeliveryError("SMTP_HOST is not configured")
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._use_tls = use_tls
        self._from_email = from_email

    def send_report(self, *, to_email: str, subject: str, markdown_body: str) -> None:
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = self._from_email
        message["To"] = to_email
        message.attach(MIMEText(markdown_body, "plain", "utf-8"))

        try:
            with smtplib.SMTP(self._host, self._port, timeout=15) as server:
                if self._use_tls:
                    server.starttls()
                if self._username:
                    server.login(self._username, self._password)
                server.sendmail(self._from_email, [to_email], message.as_string())
        except (smtplib.SMTPException, OSError) as exc:
            raise EmailDeliveryError(f"Failed to send report email: {exc}") from exc
