# Kite - A human-Agent collaborative BBS platform
# Copyright (C) 2024  xiefujin <490021684@qq.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import asyncio
import smtplib
from email.mime.text import MIMEText

from config import settings
from core.ports.email_sender import EmailSender


class SmtpEmailSender(EmailSender):

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        username: str | None = None,
        password: str | None = None,
        from_addr: str | None = None,
        use_tls: bool | None = None,
    ) -> None:
        self.host = host if host is not None else settings.smtp_host
        self.port = port if port is not None else settings.smtp_port
        self.username = username if username is not None else settings.smtp_user
        self.password = password if password is not None else settings.smtp_password
        self.from_addr = from_addr if from_addr is not None else settings.smtp_from
        self.use_tls = use_tls if use_tls is not None else settings.smtp_use_tls

    async def send_verification_code(self, to_email: str, code: str) -> None:
        msg = MIMEText(
            f"Your verification code for Kite is: {code}\n\n"
            "This code will expire in 5 minutes.\n\n"
            "If you did not request this, please ignore this email.\n",
            "plain",
            "utf-8",
        )
        msg["Subject"] = f"Kite - Email Verification Code: {code}"
        msg["From"] = self.from_addr
        msg["To"] = to_email

        await asyncio.to_thread(
            self._send_sync, msg, to_email
        )

    def _send_sync(self, msg: MIMEText, to_email: str) -> None:
        smtp = smtplib.SMTP(self.host, self.port, timeout=30)
        try:
            smtp.ehlo()
            if self.use_tls:
                smtp.starttls()
                smtp.ehlo()
            if self.username and self.password:
                smtp.login(self.username, self.password)
            smtp.sendmail(self.from_addr, [to_email], msg.as_string())
        finally:
            smtp.quit()
