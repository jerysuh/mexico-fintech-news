#!/usr/bin/python3
import os
import requests
import smtplib
import feedparser
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from googletrans import Translator  # 加回翻译库

# --- 配置部分 ---
NEWSAPI_KEY = os.getenv("NEWSAPI_KEY")
EMAIL_SENDER = os.getenv("EMAIL_SENDER")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD") 

# 接收者列表
receivers = ["suh2012@outlook.com", 
            "cl@konektamx.com",
            "IronEntrepre@gmail.com",
            "shuaiw@gmail.com",
            "kowloonjiang999@gmail.com",
            "ying.he1998@outlook.com"
]
EMAIL_RECEIVER = ", ".join(receivers)

BRANDS = [
    'kueski', 'clip', 'konfio', 'stori', 'nubank', 'albo', 'clarabank',
    'bitso', 'flink', 'kavak', 'jüsto', 'merama', 'nowports',
    'confio', 'yotepresto', 'kubo financiero', 'doopla', 'afluenta',
    'mercado pago', 'spin by oxxo', 'rappi', 'didi préstamo',
    'uallá', 'bineo', 'openbank', 'revolut mexico'
]

TOPICS = [
    'bnpl', 'buy now pay later', 'compra ahora paga después',
    'fintech', 'sofom', 'cnbv', 'banxico', 'condusef',
    'spei', 'codi', 'dimo', 'open finance', 'open banking',
    'inclusión financiera', 'medios de pago', 'neobanco',
    'digital wallet', 'billetera digital', 'crypto regulation'
]

def translate_text(text):
    """
    尝试翻译文本，如果失败（API限制），则返回原文
    """
    try:
        translator = Translator()
        # 自动检测源语言，翻译成英文
        result = translator.translate(text, dest='en')
        return result.text
    except Exception as e:
        print(f"Translation failed for '{text[:20]}...': {e}")
        return text # 降级处理：返回原文，不要崩溃

def fetch_google_news_rss():
    print("Fetching from Google News RSS...")
    articles = []
    
    queries = [
        " OR ".join(BRANDS),
        f"({' OR '.join(TOPICS)}) AND (México OR Mexico)"
    ]

    base_url = "https://news.google.com/rss/search"
    
    for q in queries:
        params = {
            'q': q,
            'hl': 'es-419', 
            'gl': 'MX',     
            'ceid': 'MX:es-419'
        }
        query_string = requests.utils.quote(params['q'])
        url = f"{base_url}?q={query_string}&hl={params['hl']}&gl={params['gl']}&ceid={params['ceid']}"
        
        feed = feedparser.parse(url)
        cutoff_date = datetime.now() - timedelta(days=2) 
        
        for entry in feed.entries:
            pub_date = None
            if hasattr(entry, 'published_parsed'):
                pub_date = datetime.fromtimestamp(time.mktime(entry.published_parsed))
            
            if pub_date and pub_date < cutoff_date:
                continue

            # 获取数据时先不翻译，发送前再翻译（节省资源）
            articles.append({
                'title': entry.title,
                'link': entry.link,
                'published': entry.published,
                'source': entry.source.title if hasattr(entry, 'source') else 'Google News'
            })
            
    return articles

def fetch_newsapi():
    print("Fetching from NewsAPI...")
    url = 'https://newsapi.org/v2/everything'
    
    yesterday = datetime.utcnow() - timedelta(days=1)
    from_date = yesterday.strftime("%Y-%m-%d")
    
    short_brands = BRANDS[:10]
    short_topics = TOPICS[:5]
    
    query = f"({' OR '.join(short_brands)}) OR (({' OR '.join(short_topics)}) AND (Mexico OR México))"
    
    params = {
        'apiKey': NEWSAPI_KEY,
        'q': query, 
        'from': from_date,
        'sortBy': 'publishedAt',
        'language': 'es',
        'pageSize': 50
    }

    try:
        response = requests.get(url, params=params)
        data = response.json()
        
        if data.get('status') != 'ok':
            print(f"NewsAPI Error: {data.get('message')}")
            return []
            
        return [{
            'title': a['title'],
            'link': a['url'],
            'published': a['publishedAt'],
            'source': a['source']['name']
        } for a in data.get('articles', [])]
        
    except Exception as e:
        print(f"NewsAPI Request Failed: {e}")
        return []

def deduplicate_articles(articles):
    seen_urls = set()
    seen_titles = set()
    unique = []
    
    for art in articles:
        url = art['link']
        title_clean = art['title'].lower().strip()
        
        if url not in seen_urls and title_clean not in seen_titles:
            seen_urls.add(url)
            seen_titles.add(title_clean)
            unique.append(art)
            
    return unique

def send_email(articles):
    if not articles:
        print("No articles to send.")
        return

    today = datetime.now().strftime("%Y-%m-%d")
    subject = f"🇲🇽 Mexican Fintech News (Translated) - {today}"

    print("Translating titles for email...")
    
    html_content = "<h2>Daily Fintech Roundup (Mexico)</h2><hr>"
    html_content += f"<p>Found {len(articles)} articles.</p><ul>"
    
    for art in articles:
        # --- 在这里进行翻译 ---
        original_title = art['title']
        translated_title = translate_text(original_title)
        
        # 如果翻译结果和原文一样，说明是英文或翻译失败，只显示一行
        if translated_title == original_title:
             display_title = f"<b>{original_title}</b>"
        else:
            # 否则显示双语
             display_title = f"<b>{translated_title}</b><br><span style='font-size:12px; color:#888;'>Orignal: {original_title}</span>"

        html_content += f"""
        <li style="margin-bottom: 20px;">
            <a href="{art['link']}" style="text-decoration:none; color:#1a0dab;">{display_title}</a><br>
            <span style="color: #666; font-size: 12px;">
                Source: {art['source']} | Date: {art['published']}
            </span>
        </li>
        """
    html_content += "</ul>"

    msg = MIMEMultipart()
    msg['From'] = EMAIL_SENDER
    msg['To'] = EMAIL_RECEIVER
    msg['Subject'] = subject
    msg.attach(MIMEText(html_content, 'html'))

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(EMAIL_SENDER, EMAIL_PASSWORD)
        server.sendmail(EMAIL_SENDER, receivers, msg.as_string())
        server.quit()
        print(f"Email sent with {len(articles)} articles!")
    except Exception as e:
        print(f"Error sending email: {e}")

if __name__ == "__main__":
    news_rss = fetch_google_news_rss()
    news_api = fetch_newsapi()
    all_news = news_rss + news_api
    final_news = deduplicate_articles(all_news)
    
    if final_news:
        send_email(final_news)
    else:
        print("No news found today.")
