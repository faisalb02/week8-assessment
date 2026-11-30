def draft_email(to: str, subject: str, body: str) -> dict:
    """
    Create a mock email.
    This function does not send a real email.
    """

    if not isinstance(to, str):
        raise ValueError("Recipient must be a string")

    if not isinstance(subject, str):
        raise ValueError("Subject must be a string")

    if not isinstance(body, str):
        raise ValueError("Body must be a string")

    to = to.strip()
    subject = subject.strip()
    body = body.strip()

    if not to or not subject or not body:
        raise ValueError("Recipient, subject and body are required")

    email = {
        "to": to,
        "subject": subject,
        "body": body,
        "status": "mock_sent"
    }

    print("Mock email created successfully")

    return email