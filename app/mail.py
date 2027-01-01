"""Sends email through Amazon SES, with Python's own mail library (SPEC.md, W5 and H8)."""

import logging
import smtplib
import ssl
from email.message import EmailMessage

log = logging.getLogger(__name__)


class Mail:
    def __init__(self, server, user, password, sender):
        self.server, self.user, self.password, self.sender = server, user, password, sender

    def send(self, to, subject, lines):
        """Returns False when it did not work. The log never shows the address (S3)."""
        if not self.server:
            return False
        try:
            message = EmailMessage()
            message["From"], message["To"], message["Subject"] = self.sender, to, subject
            message.set_content("\n\n".join(lines))
            if [address.addr_spec for address in message["To"].addresses] != [to]:
                raise ValueError("not an email address")
            with smtplib.SMTP(self.server, 587, timeout=15) as connection:
                connection.starttls(context=ssl.create_default_context())
                connection.login(self.user, self.password)
                connection.send_message(message)
        except Exception as error:  # an alert to one person must not stop the others
            log.warning("An email could not be sent: %s", type(error).__name__)
            return False
        return True
