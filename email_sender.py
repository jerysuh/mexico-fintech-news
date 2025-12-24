import smtplib
from email.mime.text import MIMEText
from secrets import EMAIL_SENDER, EMAIL_PASSWORD, EMAIL_RECIPIENT

def send_email(subject, body):
    msg = MIMEText(body, "plain", "utf-8")
    msg['Subject'] = subject
    msg['From'] = EMAIL_SENDER
    msg['To'] = EMAIL_RECIPIENT

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(EMAIL_SENDER, EMAIL_PASSWORD)
        server.sendmail(EMAIL_SENDER, EMAIL_RECIPIENT, msg.as_string())

    print("Email sent successfully!")
