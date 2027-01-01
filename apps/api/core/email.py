"""Email service abstraction.

Provides a unified interface for sending emails with pluggable providers:
- ConsoleEmailProvider: Logs emails to console (development)
- SmtpEmailProvider: Sends via SMTP server (production)
"""

import asyncio
import logging
import smtplib
import ssl
from abc import ABC, abstractmethod
from dataclasses import dataclass
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate, make_msgid, parseaddr
from html import escape
from typing import Optional

logger = logging.getLogger(__name__)


# The letters of an account, in the languages the interface is maintained in.
LETTERS = {
    "en": {
        "reset": {
            "subject": "Reset your password",
            "lead": "Somebody asked for a new password for this account.",
            "action": "Set a new password",
            "lasts": "The link works for one hour.",
            "ignore": "If it was not you, ignore this letter: the password stays as it is.",
        },
        "sign_in": {
            "subject": "Your sign-in link",
            "lead": "Here is the link you asked for.",
            "action": "Sign in",
            "lasts": "It works once and expires in {minutes} minutes.",
            "ignore": "If you did not ask to sign in, ignore this letter:"
            " nothing happens without the link.",
        },
        "verify": {
            "subject": "Confirm your e-mail address",
            "lead": "An account was created with this address.",
            "action": "Confirm the address",
            "lasts": "The link works for 24 hours.",
            "ignore": "If you did not create an account, ignore this letter.",
        },
    },
    "pl": {
        "reset": {
            "subject": "Zmiana hasła",
            "lead": "Otrzymaliśmy prośbę o zmianę hasła do tego konta.",
            "action": "Ustaw nowe hasło",
            "lasts": "Link jest ważny przez godzinę.",
            "ignore": "Jeśli to nie Ty, zignoruj tę wiadomość. Hasło pozostanie bez zmian.",
        },
        "sign_in": {
            "subject": "Link do logowania",
            "lead": "Oto link do logowania, o który prosisz.",
            "action": "Zaloguj się",
            "lasts": "Link działa raz i wygasa za {minutes} min.",
            "ignore": "Jeśli to nie Ty, zignoruj tę wiadomość. Bez tego linku nikt się nie zaloguje.",
        },
        "verify": {
            "subject": "Potwierdź swój adres e-mail",
            "lead": "Na ten adres założono konto.",
            "action": "Potwierdź adres",
            "lasts": "Link jest ważny przez 24 godziny.",
            "ignore": "Jeśli to nie Ty, zignoruj tę wiadomość.",
        },
    },
    "ru": {
        "reset": {
            "subject": "Смена пароля",
            "lead": "Мы получили просьбу сменить пароль этого аккаунта.",
            "action": "Задать новый пароль",
            "lasts": "Ссылка действует один час.",
            "ignore": "Если это не вы, не обращайте внимания на письмо: пароль останется прежним.",
        },
        "sign_in": {
            "subject": "Ссылка для входа",
            "lead": "Вот ссылка для входа, о которой вы просили.",
            "action": "Войти",
            "lasts": "Она работает один раз и перестанет действовать через {minutes} мин.",
            "ignore": "Если это не вы, не обращайте внимания на письмо: без ссылки никто не войдёт.",
        },
        "verify": {
            "subject": "Подтвердите адрес почты",
            "lead": "На этот адрес создан аккаунт.",
            "action": "Подтвердить адрес",
            "lasts": "Ссылка действует 24 часа.",
            "ignore": "Если это не вы, не обращайте внимания на письмо.",
        },
    },
}


@dataclass
class EmailMessage:
    """Email message data."""

    to: str
    subject: str
    body: str
    html_body: Optional[str] = None
    from_address: Optional[str] = None


class EmailProvider(ABC):
    """Abstract base class for email providers."""

    @abstractmethod
    async def send(self, message: EmailMessage) -> bool:
        """Send an email message.

        Args:
            message: Email message to send

        Returns:
            True if sent successfully, False otherwise
        """
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider name."""
        pass


class ConsoleEmailProvider(EmailProvider):
    """Email provider that logs emails to console.

    Useful for development and testing.
    """

    @property
    def name(self) -> str:
        return "console"

    async def send(self, message: EmailMessage) -> bool:
        """Log email to console."""
        logger.info(
            "email_sent",
            extra={
                "event": "email_sent",
                "provider": self.name,
                "to": message.to,
                "subject": message.subject,
                "body": message.body[:200] + "..." if len(message.body) > 200 else message.body,
            },
        )
        # Also print to stdout for visibility
        print(f"\n{'=' * 60}")
        print(f"EMAIL to: {message.to}")
        print(f"Subject: {message.subject}")
        print(f"{'=' * 60}")
        print(message.body)
        if message.html_body:
            print(f"\n--- HTML ---\n{message.html_body[:500]}...")
        print(f"{'=' * 60}\n")
        return True


class SmtpEmailProvider(EmailProvider):
    """Email provider that sends via SMTP."""

    def __init__(
        self,
        host: str,
        port: int,
        username: Optional[str],
        password: Optional[str],
        from_address: str,
        use_tls: bool = True,
    ):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.from_address = from_address
        self.use_tls = use_tls

    @property
    def name(self) -> str:
        return "smtp"

    def _deliver(self, msg: MIMEMultipart) -> None:
        """One conversation with the server. Port 465 is encrypted from the first byte."""
        trusted = ssl.create_default_context()
        if self.port == 465:
            connection: smtplib.SMTP = smtplib.SMTP_SSL(
                self.host, self.port, timeout=30, context=trusted
            )
        else:
            connection = smtplib.SMTP(self.host, self.port, timeout=30)
        with connection as server:
            if self.use_tls and self.port != 465:
                server.starttls(context=trusted)
            if self.username and self.password:
                server.login(self.username, self.password)
            server.send_message(msg)

    async def send(self, message: EmailMessage) -> bool:
        """Send email via SMTP."""
        msg = MIMEMultipart("alternative")
        msg["Subject"] = message.subject
        msg["From"] = message.from_address or self.from_address
        msg["To"] = message.to
        # A mail without these two is spam to most receivers.
        msg["Date"] = formatdate(localtime=False)
        msg["Message-ID"] = make_msgid(domain=parseaddr(msg["From"])[1].partition("@")[2] or None)

        # Add plain text body
        msg.attach(MIMEText(message.body, "plain"))

        # Add HTML body if provided
        if message.html_body:
            msg.attach(MIMEText(message.html_body, "html"))

        try:
            await asyncio.to_thread(self._deliver, msg)
            logger.info(
                "email_sent",
                extra={
                    "event": "email_sent",
                    "provider": self.name,
                    "to": message.to,
                    "subject": message.subject,
                },
            )
            return True
        except Exception as e:
            logger.error(
                "email_send_failed",
                extra={
                    "event": "email_send_failed",
                    "provider": self.name,
                    "to": message.to,
                    "error": str(e),
                },
            )
            return False


class EmailService:
    """Email service with provider abstraction."""

    def __init__(self, provider: EmailProvider, from_address: str):
        self.provider = provider
        self.from_address = from_address

    async def send(
        self,
        to: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        """Send an email.

        Args:
            to: Recipient email address
            subject: Email subject
            body: Plain text body
            html_body: Optional HTML body

        Returns:
            True if sent successfully
        """
        message = EmailMessage(
            to=to,
            subject=subject,
            body=body,
            html_body=html_body,
            from_address=self.from_address,
        )
        # The extensions are built on the application, so they are read when a letter goes.
        import extensions

        if not await extensions.may_mail(to):
            logger.info("email_suppressed", extra={"event": "email_suppressed", "subject": subject})
            return False
        sent = await self.provider.send(message)
        if not sent:
            await extensions.mail_failed(subject)
        return sent

    async def _send_letter(
        self, to: str, language: str, letter: str, link: str, **facts: int
    ) -> bool:
        text = LETTERS.get(language, LETTERS["en"])[letter]
        lines = [text["lasts"].format(**facts), text["ignore"]]
        plain = "\n\n".join([text["lead"], f"{text['action']}:\n{link}", *lines])
        paragraphs = [text["lead"], f'<a href="{escape(link)}">{text["action"]}</a>', *lines]
        rich = "\n".join(f"<p>{line}</p>" for line in paragraphs)
        return await self.send(
            to, text["subject"], plain, f"<html>\n<body>\n{rich}\n</body>\n</html>\n"
        )

    async def send_password_reset_email(
        self, to: str, reset_token: str, reset_url: str, language: str = "en"
    ) -> bool:
        """Send the link to a new password."""
        return await self._send_letter(to, language, "reset", f"{reset_url}?token={reset_token}")

    async def send_magic_link_email(
        self, to: str, link: str, minutes: int, language: str = "en"
    ) -> bool:
        """Send a one-time sign-in link."""
        return await self._send_letter(to, language, "sign_in", link, minutes=minutes)

    async def send_verification_email(
        self, to: str, verification_token: str, verification_url: str, language: str = "en"
    ) -> bool:
        """Send the link that confirms an address."""
        link = f"{verification_url}?token={verification_token}"
        return await self._send_letter(to, language, "verify", link)


def create_email_service(
    provider: str = "console",
    from_address: str = "noreply@example.com",
    smtp_host: Optional[str] = None,
    smtp_port: int = 587,
    smtp_username: Optional[str] = None,
    smtp_password: Optional[str] = None,
    smtp_use_tls: bool = True,
) -> EmailService:
    """Create an email service with the specified provider.

    Args:
        provider: Provider type ("console" or "smtp")
        from_address: Default from address
        smtp_*: SMTP configuration (the host is required if provider is "smtp")

    Returns:
        Configured EmailService instance
    """
    if provider == "smtp":
        # A relay on the own network, or the mail catcher, asks for no name.
        if not smtp_host or bool(smtp_username) != bool(smtp_password):
            logger.warning("SMTP configuration incomplete, falling back to console provider")
            email_provider: EmailProvider = ConsoleEmailProvider()
        else:
            email_provider = SmtpEmailProvider(
                host=smtp_host,
                port=smtp_port,
                username=smtp_username or None,
                password=smtp_password or None,
                from_address=from_address,
                use_tls=smtp_use_tls,
            )
    else:
        email_provider = ConsoleEmailProvider()

    return EmailService(provider=email_provider, from_address=from_address)


# Global email service instance
_email_service: Optional[EmailService] = None


def get_email_service() -> EmailService:
    """Get the global email service instance."""
    global _email_service
    if _email_service is None:
        from config.settings import get_settings

        settings = get_settings()
        _email_service = create_email_service(
            provider=getattr(settings, "email_provider", "console"),
            from_address=getattr(settings, "email_from_address", "noreply@example.com"),
            smtp_host=getattr(settings, "smtp_host", None),
            smtp_port=getattr(settings, "smtp_port", 587),
            smtp_username=getattr(settings, "smtp_username", None),
            smtp_password=getattr(settings, "smtp_password", None),
            smtp_use_tls=getattr(settings, "smtp_use_tls", True),
        )
    return _email_service
