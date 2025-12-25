#!/usr/bin/python3
import os
import re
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

receivers = ["suh2012@outlook.com", 
            "cl@konektamx.com",
            "IronEntrepre@gmail.com",
            "shuaiw@gmail.com",
            "kowloonjiang999@gmail.com",
            "ying.he1998@outlook.com"
] # 用于邮件头显示 
EMAIL_RECEIVER = ", ".join(receivers)

print("DEBUG: receivers =", receivers)

KEYWORDS = [
    'bnpl', 'kueski', 'lespago', 'payjoy', 'macropay', 'fintech',
    'stori', 'nubank', 'elektra', 'coppel', 'mottu', 'italika',
    'SOFOM', 'didi','inclusión financiera','Aplazo',
    'Mercado libre','mercado pago','Plata','Peso mexicano',
    'Nu','crédito', 'banco','bbva','spei','codi',
    'Préstamos','Condusef','CNBV','Banxico','stablecoin',
    'RENIAI','crypto','afterpay','affirm','revolut','sofi'
]

def fetch_news():
    url = 'https://newsapi.org/v2/everything'

    # Calculate yesterday's date (UTC)
    yesterday = datetime.utcnow() - timedelta(days=1)
    from_date = yesterday.strftime("%Y-%m-%d")
    to_date = yesterday.strftime("%Y-%m-%d")

    # Build queries
    QUERY_EN = '(' + ' OR '.join(KEYWORDS) + ') AND Mexico'
    QUERY_ES = '(' + ' OR '.join(KEYWORDS) + ') AND México'
    Q_IN_TITLE = ' OR '.join(KEYWORDS)

    base_params = {
        'sortBy': 'publishedAt',
        'apiKey': NEWSAPI_KEY,
        'from': from_date,
        'to': to_date,
        'pageSize': 100,
        'qInTitle': Q_IN_TITLE  # NewsAPI 层标题加权
    }

    # English news
    params_en = base_params.copy()
    params_en['language'] = 'en'
    params_en['q'] = QUERY_EN

    # Spanish news
    params_es = base_params.copy()
    params_es['language'] = 'es'
    params_es['q'] = QUERY_ES

    # -----------------------------
    # 三次查询（English + Spanish）
    # -----------------------------
    all_articles = []

    for _ in range(3):
        response_en = requests.get(url, params=params_en)
        response_es = requests.get(url, params=params_es)

        if response_en.status_code == 200:
            all_articles.extend(response_en.json().get('articles', []))

        if response_es.status_code == 200:
            all_articles.extend(response_es.json().get('articles', []))

    # 如果三次都失败
    if not all_articles:
        return "Error: Unable to fetch news after 3 attempts."

    # -----------------------------
    # 自动去重（按 URL）
    # -----------------------------
    seen_urls = set()
    unique_articles = []
    for article in all_articles:
        url = article.get('url', '')
        if url and url not in seen_urls:
            seen_urls.add(url)
            unique_articles.append(article)

    # -----------------------------
    # 严格标题过滤（正则 + 单词边界）
    # -----------------------------
    def title_contains_keyword(title):
        title_lower = title.lower()

        for kw in KEYWORDS:
            kw_lower = kw.lower()
            pattern = r'\b' + re.escape(kw_lower) + r'\b'
            if re.search(pattern, title_lower):
                return True

        return False

    unique_articles = [
        a for a in unique_articles
        if title_contains_keyword(a.get('title', ''))
    ]

    # -----------------------------
    # 翻译 + 格式化输出
    # -----------------------------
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
    msg['To'] = EMAIL_RECEIVER  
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
