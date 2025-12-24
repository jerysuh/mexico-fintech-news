import yaml
import datetime
from search_news import search_news
from email_sender import send_email
from secrets import OPENAI_API_KEY
import openai

# === 加载一般配置 ===
with open("config.yaml", "r") as f:
    config = yaml.safe_load(f)

openai.api_key = OPENAI_API_KEY
model = config["schedule"].get("summary_model", "gpt-5")

# === 定义主题 ===
topics = ["fintech México", "regulación fintech", "CNBV", "Coppel", "Elektra", "Payjoy", "Lespago"]

# === 搜索新闻 ===
all_results = []
for topic in topics:
    results = search_news(topic)
    all_results.extend(results)

# === GPT 翻译与摘要 ===
def summarize_text(text):
    prompt = f"Translate to English and summarize briefly in 2–3 sentences:\n{text}"
    completion = openai.ChatCompletion.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    return completion["choices"][0]["message"]["content"]

summaries = []
for r in all_results:
    summary = summarize_text(r['snippet'])
    summaries.append(f"- **{r['title']}**: {summary}\n({r['link']})")

body = (
    f"### 🇲🇽 Mexico Fintech & Competitor Daily Brief – {datetime.date.today()}\n\n"
    + "\n".join(summaries)
)

# === 发邮件 ===
send_email(
    subject=f"[Daily Fintech & Competitor News] Mexico – {datetime.date.today()}",
    body=body,
)
