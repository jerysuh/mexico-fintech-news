#!/usr/bin/python3
import os

EMAIL_RECEIVER = os.getenv("EMAIL_RECEIVER") 
print("DEBUG: Raw EMAIL_RECEIVER =", repr(EMAIL_RECEIVER))

import requests
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from googletrans import Translator

# Load environment variables
NEWSAPI_KEY = os.getenv("NEWSAPI_KEY")
EMAIL_SENDER = os.getenv("EMAIL_SENDER")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
#EMAIL_RECEIVER = os.getenv("EMAIL_RECEIVER")

# Safety check
if not EMAIL_RECEIVER:
    raise ValueError("EMAIL_RECEIVER environment variable is missing.")

# IMPORTANT: GitHub Actions may break comma-separated values.
# Use semicolon-separated emails in Secrets:  a@x.com;b@y.com
receivers = [email.strip() for email in EMAIL_RECEIVER.split(";")]

# === NEW: Print receivers for debugging === 
print("DEBUG: Raw EMAIL_RECEIVER =", EMAIL_RECEIVER) 
print("DEBUG: Parsed receivers list =", receivers)

KEYWORDS = [
    'bnpl', 'kueski', 'lespago', 'payjoy', 'macropay', 'fintech',
    'stori', 'nubank', 'elektra', 'coppel', 'mottu', 'italika',
    'omo', 'SOFOM', 'didi'
]

# NewsAPI does NOT support explicit AND reliably → use implicit AND
QUERY = '(' + ' OR '.join(KEYWORDS) + ') (Mexico OR México)'


def fetch_news():
    url = 'https://newsapi.org/v2/everything'

    # Calculate yesterday's date (UTC)
    yesterday = datetime.utcnow() - timedelta(days=1)
    from_date = yesterday.strftime("%Y-%m-%d")
    to_date = yesterday.strftime("%Y-%m-%d")

    base_params = {
        'q': QUERY,
        'sortBy': 'publishedAt',
        'apiKey': NEWSAPI_KEY,
        'from': from_date,
        'to': to_date,
        'pageSize': 50
    }

    params_en = base_params.copy()
    params_en['language'] = 'en'

    params_es = base_params.copy()
    params_es['language'] = 'es'

    response_en = requests.get(url, params=params_en)
    response_es = requests.get(url, params=params_es)

    if response_en.status_code != 200:
        return f"Error fetching English news: {response_en.status_code}"
    if response_es.status_code != 200:
        return f"Error fetching Spanish news: {response_es.status_code}"

    articles_en = response_en.json().get('articles', [])
    articles_es = response_es.json().get('articles', [])
    all_articles = articles_en + articles_es

    # Deduplicate by URL
    seen_urls = set()
    unique_articles = []
    for article in all_articles:
        url = article.get('url', '')
        if url and url not in seen_urls:
            seen_urls.add(url)
            unique_articles.append(article)

    translator = Translator()
    news_content = ""

    for article in unique_articles:
        title = article.get('title', 'No title available')
        url = article.get('url', 'No URL available')
        published = article.get('publishedAt', 'Unknown')

        try:
            detected_lang = translator.detect(title).lang
            if detected_lang == 'es':
                english_title = translator.translate(title, src='es', dest='en').text
                news_content += (
                    f"Title (ES): {title}\n"
                    f"Title (EN): {english_title}\n"
                    f"Published: {published}\n"
                    f"Link: {url}\n\n"
                )
            else:
                news_content += (
                    f"Title: {title}\n"
                    f"Published: {published}\n"
                    f"Link: {url}\n\n"
                )
        except Exception:
            news_content += (
                f"Title: {title}\n"
                f"Published: {published}\n"
                f"Link: {url}\n\n"
            )

    return news_content or "No new articles found yesterday."


def send_email(content):
    today = datetime.now().strftime("%Y-%m-%d")
    subject = f"Daily Mexican Fintech News - {today}"

    msg = MIMEMultipart()
    msg['From'] = EMAIL_SENDER
    msg['To'] = ", ".join(receivers)  # prettier display
    msg['Subject'] = subject

    body = f"Here are the latest news articles related to Mexican fintech keywords:\n\n{content}"
    msg.attach(MIMEText(body, 'plain'))

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(EMAIL_SENDER, EMAIL_PASSWORD)
        server.sendmail(EMAIL_SENDER, receivers, msg.as_string())
        server.quit()
        print("Email sent successfully!")
    except Exception as e:
        print(f"Error sending email: {e}")


if __name__ == "__main__":
    news = fetch_news()
    send_email(news)
