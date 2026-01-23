#!/usr/bin/python3
import os
import requests
import smtplib
import feedparser
import time
import re
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from googletrans import Translator

# --- 配置部分 ---
NEWSAPI_KEY = os.getenv("NEWSAPI_KEY")
EMAIL_SENDER = os.getenv("EMAIL_SENDER")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD") 

receivers = ["sux@outlook.com"]
EMAIL_RECEIVER = ", ".join(receivers)

# --- 1. 关键词优化 ---

# 安全品牌 (Unique Brands)：这些名字很独特，直接搜通常没问题
SAFE_BRANDS = [
    'kueski', 'konfio', 'stori', 'nubank', 'clarabank',
    'bitso', 'flink', 'kavak', 'merama', 'nowports',
    'yotepresto', 'kubo financiero', 'doopla', 'afluenta',
    'mercado pago', 'spin by oxxo', 'rappi', 'didi préstamo',
    'uallá', 'bineo', 'openbank', 'revolut mexico'
]

# 歧义品牌 (Ambiguous Brands)：必须配合上下文才能确认是Fintech
# 格式：'品牌名': ['必须包含的上下文词1', '上下文词2', ...]
AMBIGUOUS_BRANDS = {
    'clip': ['pagos', 'terminal', 'fintech', 'lector', 'tarjeta', 'unicornio'],
    'plata': ['card', 'tarjeta', 'fintech', 'crédito'],
    'jüsto': ['supermercado', 'weder', 'online', 'digital', 'startup'],
    'justo': ['supermercado', 'weder', 'online', 'digital', 'startup'], # 防止没写变音符号
    'albo': ['banco', 'fintech', 'cuenta', 'tarjeta']
}

# 行业话题 (Topics)
TOPICS = [
    'bnpl', '"buy now pay later"', '"compra ahora paga después"', # 加引号强制短语匹配
    'fintech', 'sofom', 'cnbv', 'banxico', 'condusef',
    'spei', 'codi', 'dimo', 'open finance', 'open banking',
    'inclusión financiera', 'neobanco',
    'billetera digital', 'crypto regulation', 'stablecoin'
]

# --- 2. 垃圾清洗黑名单 (Blacklist) ---
# 如果标题包含这些词，直接扔掉
EXCLUDED_KEYWORDS = [
    'marvel', 'cine', 'película', 'netflix', 'hbo', 'disney', 'actor', 'actriz', 
    'temporada', 'episodio', 'capítulo', 'tráiler', 'estreno', 
    'zapatos', 'botines', 'moda', 'ropa', 'vestido', 'zara', 'h&m', 'camper',
    'gato', 'perro', 'mascota', 'veterinario', 'clip de plástico',
    'lidl', 'aldi', 'oferta', 'descuento', 'chollos', 'taladro', 'bricolaje',
    'fútbol', 'soccer', 'liga mx',
    'bridgerton', 'dicaprio'
]

def translate_text(text):
    try:
        translator = Translator()
        result = translator.translate(text, dest='en')
        return result.text
    except Exception as e:
        print(f"Translation failed: {e}")
        return text

def is_article_relevant(title, link):
    """
    核心过滤逻辑：决定一篇文章是否保留
    """
    title_lower = title.lower()
    
    # --- 修复点：黑名单检查改为正则匹配 (Word Boundary) ---
    for bad_word in EXCLUDED_KEYWORDS:
        # 1. 对关键词进行正则转义 (防止关键词里有 . * 等特殊符号)
        # 2. 加上 \b 表示单词边界
        # 效果：'ropa' 只会匹配 "ropa"，不会匹配 "Europa"
        pattern = r'\b' + re.escape(bad_word) + r'\b'
        
        if re.search(pattern, title_lower):
            print(f"Filtered out (Blacklist): {bad_word} found in '{title}'")
            return False
    # ----------------------------------------------------

    # 2. 检查歧义品牌 (Context Check)
    for brand, context_words in AMBIGUOUS_BRANDS.items():
        if re.search(r'\b' + re.escape(brand) + r'\b', title_lower):
            has_context = any(ctx in title_lower for ctx in context_words)
            if not has_context:
                print(f"Filtered out (Ambiguous): '{brand}' without context in '{title}'")
                return False
            else:
                return True 

    # 3. 检查安全品牌
    for brand in SAFE_BRANDS:
        if brand in title_lower:
            return True

    # 4. 检查话题
    for topic in TOPICS:
        clean_topic = topic.replace('"', '') 
        if clean_topic in title_lower:
            return True

    return False

def fetch_google_news_rss():
    print("Fetching from Google News RSS...")
    articles = []
    
    # 构造查询：只查 Top Brands 和 Topics
    # Google RSS 支持加引号强制匹配短语
    
    safe_brands_str = " OR ".join(SAFE_BRANDS)
    # 对于歧义词，我们在 RSS 查询阶段就加上简单的限定，减少垃圾数据量
    ambiguous_query = "(Clip AND (pagos OR fintech)) OR (Plata AND (tarjeta OR fintech)) OR (Jüsto AND supermercado)"
    
    topic_query = f"({' OR '.join(TOPICS)}) AND (México OR Mexico)"
    
    # 合并成两个大查询以避免 URL 过长
    queries = [
        f"{safe_brands_str} OR {ambiguous_query}",
        topic_query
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

            # --- 在这里调用严格过滤器 ---
            if is_article_relevant(entry.title, entry.link):
                articles.append({
                    'title': entry.title,
                    'link': entry.link,
                    'published': entry.published,
                    'source': entry.source.title if hasattr(entry, 'source') else 'Google News'
                })
            
    return articles

def fetch_newsapi():
    print("Fetching from NewsAPI...")
    # NewsAPI 免费版不适合跑太多复杂逻辑，只跑最核心的
    url = 'https://newsapi.org/v2/everything'
    
    yesterday = datetime.utcnow() - timedelta(days=1)
    from_date = yesterday.strftime("%Y-%m-%d")
    
    # 精简查询
    short_brands = SAFE_BRANDS[:10]
    query = f"({' OR '.join(short_brands)}) OR Fintech OR BNPL OR SOFOM"
    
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
        
        raw_articles = [{
            'title': a['title'],
            'link': a['url'],
            'published': a['publishedAt'],
            'source': a['source']['name']
        } for a in data.get('articles', [])]

        # 同样应用严格过滤器
        return [a for a in raw_articles if is_article_relevant(a['title'], a['link'])]
        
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
    subject = f"🇲🇽 Mexican Fintech News (Filtered) - {today}"

    print(f"Preparing email with {len(articles)} articles...")
    
    html_content = "<h2>Daily Fintech Roundup (Mexico)</h2><hr>"
    html_content += f"<p>Found {len(articles)} relevant articles.</p><ul>"
    
    for art in articles:
        original_title = art['title']
        translated_title = translate_text(original_title)
        
        if translated_title == original_title:
             display_title = f"<b>{original_title}</b>"
        else:
             display_title = f"<b>{translated_title}</b><br><span style='font-size:12px; color:#888;'>Original: {original_title}</span>"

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
        print("No relevant news found today.")
