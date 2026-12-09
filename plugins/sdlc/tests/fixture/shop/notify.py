"""Outbound customer email. Sends through the shop's mail provider."""


def send_email(to: str, subject: str, body: str) -> None:
    # Real sending lives behind the provider client; tests patch this.
    raise NotImplementedError("mail provider not configured")
