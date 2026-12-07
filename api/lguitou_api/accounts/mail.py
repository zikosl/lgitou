"""Send a login code by email, through any SMTP account.

Set SMTP_HOST and SMTP_FROM, plus SMTP_USER and SMTP_PASSWORD when the server
asks for them. SMTP_PORT is 587 (STARTTLS) by default; 465 means TLS from the
start. Nothing is ever sent in clear text. Without a host or a sender address
there is no mail, and no code is made.

The address and the code are never written to the logs.
"""

import os
import smtplib
import ssl
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from email.message import EmailMessage

from lguitou_api.accounts import otp

TLS_PORT = 465
STARTTLS_PORT = 587
TIMEOUT_SECONDS = 10


class MailError(RuntimeError):
    """The code did not leave."""


@dataclass(frozen=True)
class Server:
    host: str
    port: int
    sender: str
    user: str = ""
    password: str = field(default="", repr=False)


def load(environ: Mapping[str, str] | None = None) -> Server | None:
    environ = os.environ if environ is None else environ

    def value(name: str) -> str:
        return environ.get(name, "").strip()

    host, sender = value("SMTP_HOST"), value("SMTP_FROM")
    if not host or not sender:
        return None
    port = value("SMTP_PORT") or str(STARTTLS_PORT)
    if not port.isdigit():
        return None
    return Server(host, int(port), sender, value("SMTP_USER"), value("SMTP_PASSWORD"))


def message(server: Server, email: str, code: str) -> EmailMessage:
    mail = EmailMessage()
    mail["From"] = server.sender
    mail["To"] = email
    mail["Subject"] = f"{code} · كود الدخول لقيتو · Code Lguitou"
    minutes = int(otp.LIFETIME.total_seconds() // 60)
    mail.set_content(
        f"كود الدخول تاعك: {code}\n"
        f"يخدم {minutes} دقايق. إذا ما طلبتوش، ما تدير والو.\n"
        "\n"
        f"Ton code de connexion : {code}\n"
        f"Il reste valable {minutes} minutes. Si tu ne l'as pas demandé, ignore ce message.\n"
    )
    return mail


def send(server: Server, email: str, code: str) -> None:
    context = ssl.create_default_context()
    try:
        if server.port == TLS_PORT:
            client = smtplib.SMTP_SSL(
                server.host, server.port, timeout=TIMEOUT_SECONDS, context=context
            )
        else:
            client = smtplib.SMTP(server.host, server.port, timeout=TIMEOUT_SECONDS)
        with client:
            if server.port != TLS_PORT:
                client.starttls(context=context)
            if server.user:
                client.login(server.user, server.password)
            client.send_message(message(server, email, code))
    except (OSError, smtplib.SMTPException) as problem:
        # The text of the problem may hold the address: only its type is kept.
        raise MailError(type(problem).__name__) from None


def sender() -> Callable[[str, str], None] | None:
    server = load()
    if server is None:
        return None
    return lambda email, code: send(server, email, code)
