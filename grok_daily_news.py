#!/usr/bin/python3
import os
import requests
import smtplib
import feedparser # 需在 requirements.txt 中添加
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta

# --- 配置部分 ---
NEWSAPI_KEY = os.getenv("NEWSAPI_KEY")
EMAIL_SENDER = os.getenv("EMAIL_SENDER")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD") # 这里用你的应用专用密码

# 接收者列表
receivers = ["suh2012@outlook.com", 
            "cl@konektamx.com",
            "IronEntrepre@gmail.com",
            "shuaiw@gmail.com",
            "kowloonjiang999@gmail.com",
            "ying.he1998@outlook.com"
]
EMAIL_RECEIVER = ", ".join(receivers)

# 关键词分类优化
# 1. 强特征词：只要出现这些词，基本就是目标新闻（不需要强制加 "Mexico" 限制，或者本身就在拉美语境下）
BRANDS = [
    'kueski', 'clip', 'konfio', 'stori', 'nubank', 'albo', 'clarabank',
    'bitso', 'flink', 'kavak', 'jüsto', 'merama', 'nowports',
    'confio', 'yotepresto', 'kubo financiero', 'doopla', 'afluenta',
    'mercado pago', 'spin by oxxo', 'rappi', 'didi préstamo',
    'uallá', 'bineo', 'openbank', 'revolut mexico'
]

# 2. 通用词：这些词太宽泛，必须配合 "Mexico" 上下文一起搜
TOPICS = [
    'bnpl', 'buy now pay later', 'compra ahora paga después',
    'fintech', 'sofom', 'cnbv', 'banxico', 'condusef',
    'spei', 'codi', 'dimo', 'open finance', 'open banking',
    'inclusión financiera', 'medios de pago', 'neobanco',
    'digital wallet', 'billetera digital', 'crypto regulation'
]

def fetch_google_news_rss():
    """
    使用 Google News RSS 获取新闻 (覆盖率通常比 NewsAPI 高)
    """
    print("Fetching from Google News RSS...")
    articles = []
    
    # 构建查询语句：(Brand1 OR Brand2 ...) OR ((Topic1 OR Topic2...) AND Mexico)
    # 注意：Google RSS URL 长度有限制，如果词太多，建议分两次查。
    # 这里我们演示分两次查以确保覆盖率。
    
    queries = [
        # 查询 1: 关注品牌 (限制在墨西哥版 Google News)
        " OR ".join(BRANDS),
        # 查询 2: 关注行业话题
        f"({' OR '.join(TOPICS)}) AND (México OR Mexico)"
    ]

    base_url = "https://news.google.com/rss/search"
    
    for q in queries:
        params = {
            'q': q,
            'hl': 'es-419', # 拉美西班牙语
            'gl': 'MX',     # 地理位置：墨西哥
            'ceid': 'MX:es-419'
        }
        # 构造 URL (feedparser 处理 params 不太方便，手动拼接更稳)
        query_string = requests.utils.quote(params['q'])
        url = f"{base_url}?q={query_string}&hl={params['hl']}&gl={params['gl']}&ceid={params['ceid']}"
        
        feed = feedparser.parse(url)
        
        # 过滤最近 24-48 小时的新闻 (RSS 有时会给旧的)
        cutoff_date = datetime.now() - timedelta(days=2) 
        
        for entry in feed.entries:
            # 尝试解析时间，如果解析失败默认收录
            pub_date = None
            if hasattr(entry, 'published_parsed'):
                pub_date = datetime.fromtimestamp(time.mktime(entry.published_parsed))
            
            if pub_date and pub_date < cutoff_date:
                continue # 太旧了

            articles.append({
                'title': entry.title,
                'link': entry.link,
                'published': entry.published,
                'source': entry.source.title if hasattr(entry, 'source') else 'Google News'
            })
            
    return articles

def fetch_newsapi():
    """
    使用 NewsAPI 获取新闻 (作为补充)
    """
    print("Fetching from NewsAPI...")
    url = 'https://newsapi.org/v2/everything'
    
    yesterday = datetime.utcnow() - timedelta(days=1)
    from_date = yesterday.strftime("%Y-%m-%d")
    
    # 构造查询：只查 Top Brands 和 Topics，避免 URL 过长
    # 移除 qInTitle，改用全文搜索 (q)
    # NewsAPI 免费版 query 长度限制较严格 (500 chars)，我们需要精简
    
    # 精简版查询，防止 426 错误
    short_brands = BRANDS[:10] # 取最重要的前10个
    short_topics = TOPICS[:5]  # 取最重要的前5个
    
    query = f"({' OR '.join(short_brands)}) OR (({' OR '.join(short_topics)}) AND (Mexico OR México))"
    
    params = {
        'apiKey': NEWSAPI_KEY,
        'q': query, 
        'from': from_date,
        'sortBy': 'publishedAt',
        'language': 'es', # 优先西语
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
    """
    去重逻辑：优先保留 URL 不同的，如果标题极其相似也去掉
    """
    seen_urls = set()
    seen_titles = set()
    unique = []
    
    for art in articles:
        url = art['link']
        # 简单清理标题以便比较 (转小写，去空格)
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
    subject = f"🇲🇽 Mexican Fintech & BNPL News - {today}"

    # 生成 HTML 内容，看起来更舒服
    html_content = "<h2>Daily Fintech Roundup (Mexico)</h2><hr>"
    html_content += f"<p>Found {len(articles)} articles.</p><ul>"
    
    for art in articles:
        html_content += f"""
        <li style="margin-bottom: 15px;">
            <b><a href="{art['link']}">{art['title']}</a></b><br>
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
    msg.attach(MIMEText(html_content, 'html')) # 发送 HTML 格式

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
    # 1. 获取两路数据
    news_rss = fetch_google_news_rss()
    news_api = fetch_newsapi()
    
    # 2. 合并数据
    all_news = news_rss + news_api
    
    # 3. 去重
    final_news = deduplicate_articles(all_news)
    
    # 4. 发送
    if final_news:
        send_email(final_news)
    else:
        print("No news found today.")
