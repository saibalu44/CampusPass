"""Send a receipt only after a successful seat reservation."""
import os
import re
import smtplib
import ssl
from email.message import EmailMessage


def valid_email(value):
    return (isinstance(value, str) and len(value) <= 254 and value.isascii()
            and re.fullmatch(r"[A-Za-z0-9_+%.'-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", value)
            and ".." not in value)


def send(recipient, account, attendee, event, seat, reference, price):
    sender = os.getenv("CAMPUS_MAIL_USER")
    password = os.getenv("CAMPUS_MAIL_PASSWORD")
    if not sender or not password:
        return "unconfigured"
    try:
        message = EmailMessage()
        message["From"] = sender
        message["To"] = recipient
        message["Subject"] = "Campus Pass booking confirmation " + reference
        message.set_content(
            f"Hello {attendee},\n\nYour seat is confirmed.\n"
            f"Account: {account}\nAttendee: {attendee}\nSeat number: {seat}\n"
            f"Program: {event['title']}\nCollege: {event['college']}\n"
            f"Venue: {event['venue']}, {event['city']}\nDate: {event['date']}\n"
            f"Ticket price: INR {price // 100}.{price % 100:02d}\nBooking reference: {reference}\n"
        )
        with smtplib.SMTP_SSL(os.getenv("CAMPUS_MAIL_HOST", "smtp.gmail.com"),
                              int(os.getenv("CAMPUS_MAIL_PORT", "465")),
                              timeout=5, context=ssl.create_default_context()) as smtp:
            smtp.login(sender, password)
            smtp.send_message(message)
        return "accepted"
    except (OSError, smtplib.SMTPException, ValueError, UnicodeError):
        return "failed"
