#!/usr/bin/python3
import os
import os
import requests
import smtplib
from email.mime.text import MIMEText
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from googletrans import Translator

# Note: You'll need to sign up for a free API key at https://newsapi.org/ and replace 'YOUR_NEWSAPI_KEY' below.
# This script uses NewsAPI to fetch news. It searches for articles in Spanish from Mexico-related sources.
# Run this script daily via a scheduler like cron (on Linux/Mac) or Task Scheduler (on Windows).

NEWSAPI_KEY = os.getenv("NEWSAPI_KEY") 
EMAIL_SENDER = os.getenv("EMAIL_SENDER") 
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD") 
EMAIL_RECEIVER = os.getenv("EMAIL_RECEIVER")

KEYWORDS = ['bnpl', 'kueski', 'lespago', 'payjoy', 'macropay', 'fintech', 'stori', 'nubank', 'elektra', 'coppel', 'mottu', 'italika', 'omo', 'SOFOM', 'didi']
QUERY = '(' + ' OR '.join(KEYWORDS) + ')(Mexico OR México)'  # Combine keywords into a query

def fetch_news():
    url = 'https://newsapi.org/v2/everything'

    # === NEW === 计算“昨天”的日期范围
    yesterday = datetime.now() - timedelta(days=1)
    from_date = yesterday.strftime("%Y-%m-%d")
    to_date = yesterday.strftime("%Y-%m-%d")

    # === NEW === 限制只抓昨天的新闻
    base_params = {
        'q': QUERY,
        'sortBy': 'publishedAt',
        'apiKey': NEWSAPI_KEY,
        'from': from_date,
        'to': to_date,
        'pageSize': 50
    }

    # === CHANGED === 英文 + 西班牙文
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

    # 去重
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
        except Exception as e:
            news_content += f"Title: {title}\nLink: {url}\n\n"

    return news_content or "No new articles found yesterday."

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


'''

def fetch_news():
    url = 'https://newsapi.org/v2/everything'
    # Fetch both English and Spanish news by running two API calls and combining results
    params_en = {
        'q': QUERY,
        'language': 'en',
        'domains': None,
        'sortBy': 'publishedAt',
        'apiKey': NEWSAPI_KEY,
        'pageSize': 20
    }
    params_es = {
        'q': QUERY,
        'language': 'es',
        'domains': None,
        'sortBy': 'publishedAt',
        'apiKey': NEWSAPI_KEY,
        'pageSize': 20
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
    '''