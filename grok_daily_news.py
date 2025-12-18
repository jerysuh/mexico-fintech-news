#!/usr/bin/python3
import os
import requests
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from googletrans import Translator

# Note: You'll need to sign up for a free API key at https://newsapi.org/ and replace 'YOUR_NEWSAPI_KEY' below.
# This script uses NewsAPI to fetch news. It searches for articles in Spanish from Mexico-related sources.
# Run this script daily via a scheduler like cron (on Linux/Mac) or Task Scheduler (on Windows).

NEWSAPI_KEY = '04354a238ed444fe9c0dff3edd2ce9fc'  # Replace with your actual NewsAPI key
EMAIL_SENDER = 'cdmxsu2025@gmail.com'  # Your email address
EMAIL_PASSWORD = 'gkqzbzmhuhlmnlrd'  # Use app-specific password if using Gmail (enable 2FA and generate one)
EMAIL_RECEIVER = 'suh2012@outlook.com'  # Your email address to receive the news

KEYWORDS = ['bnpl', 'kueski', 'lespago', 'payjoy', 'macropay', 'fintech', 'stori', 'nubank', 'elektra', 'coppel', 'mottu', 'italika', 'omo', 'didi']
QUERY = '(' + ' OR '.join(KEYWORDS) + ') Mexico fintech'  # Combine keywords into a query

def fetch_news():
    url = 'https://newsapi.org/v2/everything'
    # Fetch both English and Spanish news by running two API calls and combining results
    params_en = {
        'q': QUERY,
        'language': 'en',
        'domains': None,
        'sortBy': 'publishedAt',
        'apiKey': NEWSAPI_KEY,
        'pageSize': 10
    }
    params_es = {
        'q': QUERY,
        'language': 'es',
        'domains': None,
        'sortBy': 'publishedAt',
        'apiKey': NEWSAPI_KEY,
        'pageSize': 10
    }
    response_en = requests.get(url, params=params_en)
    response_es = requests.get(url, params=params_es)
    
    # Check for errors in both responses
    if response_en.status_code != 200:
        return f"Error fetching English news: {response_en.status_code}"
    if response_es.status_code != 200:
        return f"Error fetching Spanish news: {response_es.status_code}"
    
    # Combine articles from both responses
    articles_en = response_en.json().get('articles', [])
    articles_es = response_es.json().get('articles', [])
    all_articles = articles_en + articles_es
    
    # Remove duplicates based on URL
    seen_urls = set()
    unique_articles = []
    for article in all_articles:
        url = article.get('url', '')
        if url and url not in seen_urls:
            seen_urls.add(url)
            unique_articles.append(article)
    
    news_content = ""
    translator = Translator()
    for article in unique_articles:
        title = article.get('title', 'No title available')
        url = article.get('url', 'No URL available')
        # Detect if title is in Spanish and translate if needed
        try:
            detected_lang = translator.detect(title).lang
            if detected_lang == 'es':
                english_title = translator.translate(title, src='es', dest='en').text
                news_content += f"Title (ES): {title}\nTitle (EN): {english_title}\nLink: {url}\n\n"
            else:
                # Already in English or other language
                news_content += f"Title: {title}\nLink: {url}\n\n"
        except Exception as e:
            # If translation fails, just use the original title
            print(f"Translation error for '{title}': {e}")
            news_content += f"Title: {title}\nLink: {url}\n\n"
    
    return news_content or "No new articles found today."

def send_email(content):
    today = datetime.now().strftime("%Y-%m-%d")
    subject = f"Daily Mexican Fintech News - {today}"
    
    msg = MIMEMultipart()
    msg['From'] = EMAIL_SENDER
    msg['To'] = EMAIL_RECEIVER
    msg['Subject'] = subject
    
    body = f"Here are the latest news articles related to Mexican fintech keywords:\n\n{content}"
    msg.attach(MIMEText(body, 'plain'))
    
    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)  # For Gmail; adjust for other providers
        server.starttls()
        server.login(EMAIL_SENDER, EMAIL_PASSWORD)
        server.sendmail(EMAIL_SENDER, EMAIL_RECEIVER, msg.as_string())
        server.quit()
        print("Email sent successfully!")
    except Exception as e:
        print(f"Error sending email: {e}")

if __name__ == "__main__":
    news = fetch_news()
    send_email(news)
