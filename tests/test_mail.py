"""Tests for sending email (SPEC.md, W5 and W7). A pretend mail server is used."""

import smtplib

import pytest

from app.mail import Mail


class PretendServer:
    sent = []

    def __init__(self, host, port, timeout):
        self.log = [("connect", host, port)]

    def __enter__(self):
        return self

    def __exit__(self, *error):
        PretendServer.sent.append(self.log)

    def starttls(self, context):
        self.log.append(("starttls", context.check_hostname))

    def login(self, user, password):
        if password == "wrong":
            raise smtplib.SMTPAuthenticationError(535, b"no")
        self.log.append(("login", user, password))

    def send_message(self, message):
        self.log.append(("message", message["From"], message["To"], message["Subject"], message.get_content().strip()))


@pytest.fixture(autouse=True)
def pretend_server(monkeypatch):
    PretendServer.sent = []
    monkeypatch.setattr(smtplib, "SMTP", PretendServer)


def test_the_email_goes_out_encrypted():
    mail = Mail("mail.example.com", "user", "password", "alerts@example.com")
    assert mail.send("committee@example.com", "Book now", ["Book now", "The water will finish today."])
    assert PretendServer.sent == [[
        ("connect", "mail.example.com", 587),
        ("starttls", True),
        ("login", "user", "password"),
        ("message", "alerts@example.com", "committee@example.com", "Book now", "Book now\n\nThe water will finish today."),
    ]]  # fmt: skip


def test_a_failure_does_not_crash_and_shows_no_address(caplog):
    assert not Mail("mail.example.com", "user", "wrong", "alerts@example.com").send("committee@example.com", "Hi", ["text"])
    assert "SMTPAuthenticationError" in caplog.text
    assert "committee" not in caplog.text


def test_a_strange_address_does_not_crash():
    mail = Mail("mail.example.com", "user", "password", "alerts@example.com")
    for address in ("=?utf-8?q?=0abcc?=@x.y", "a@b\nBcc: c@d.e", "a@x..y"):
        assert not mail.send(address, "Hi", ["text"])
    assert not any("message" in step[0] for log in PretendServer.sent for step in log)


def test_without_settings_no_email_is_sent():
    assert not Mail("", "", "", "").send("committee@example.com", "Hi", ["text"])
    assert PretendServer.sent == []
