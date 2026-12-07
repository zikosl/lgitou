"""The SMTP sender. No network: the client of smtplib is replaced."""

import smtplib

import pytest

from lguitou_api.accounts import mail

ENV = {"SMTP_HOST": "smtp.example.test", "SMTP_FROM": "codes@example.test"}


class Client:
    """Records what smtplib would have been asked to do."""

    def __init__(self, steps, fail=False):
        self.steps = steps
        self.fail = fail

    def __call__(self, host, port, timeout, context=None):
        self.steps.append(("connect", host, port))
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context):
        self.steps.append(("starttls",))

    def login(self, user, password):
        self.steps.append(("login", user))

    def send_message(self, message):
        if self.fail:
            raise smtplib.SMTPRecipientsRefused({message["To"]: (550, b"no")})
        self.steps.append(("send", message["To"], message.get_content()))


@pytest.mark.parametrize(
    "environ",
    [{}, {"SMTP_HOST": "smtp.example.test"}, {"SMTP_FROM": "codes@example.test"},
     {**ENV, "SMTP_PORT": "mail"}],
)
def test_half_a_configuration_is_none(environ):
    assert mail.load(environ) is None


def test_the_password_is_not_in_the_description():
    server = mail.load({**ENV, "SMTP_USER": "u", "SMTP_PASSWORD": "hidden-word"})
    assert server.port == 587 and "hidden-word" not in repr(server)


def test_the_connection_is_encrypted_before_the_login(monkeypatch):
    steps = []
    monkeypatch.setattr(smtplib, "SMTP", Client(steps))
    server = mail.load({**ENV, "SMTP_USER": "u", "SMTP_PASSWORD": "p"})
    mail.send(server, "seller@example.test", "123456")
    assert [step[0] for step in steps] == ["connect", "starttls", "login", "send"]
    assert steps[-1][1] == "seller@example.test" and "123456" in steps[-1][2]


def test_port_465_is_encrypted_from_the_start(monkeypatch):
    steps = []
    monkeypatch.setattr(smtplib, "SMTP_SSL", Client(steps))
    mail.send(mail.load({**ENV, "SMTP_PORT": "465"}), "seller@example.test", "123456")
    assert [step[0] for step in steps] == ["connect", "send"]


def test_a_refusal_keeps_the_address_out(monkeypatch):
    monkeypatch.setattr(smtplib, "SMTP", Client([], fail=True))
    with pytest.raises(mail.MailError) as caught:
        mail.send(mail.load(ENV), "seller@example.test", "123456")
    assert str(caught.value) == "SMTPRecipientsRefused"
