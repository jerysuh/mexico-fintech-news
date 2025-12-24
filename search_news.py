import requests
import datetime
from secrets import GOOGLE_API_KEY, GOOGLE_CSE_ID

def search_news(query):
    today = datetime.date.today()
    params = {
        'q': query,
        'cx': GOOGLE_CSE_ID,
        'key': GOOGLE_API_KEY,
        'dateRestrict': 'd2',
        'num': 5,
        'lr': 'lang_es,lang_en'
    }
    resp = requests.get('https://www.googleapis.com/customsearch/v1', params=params)
    if resp.status_code != 200:
        print("Google API error:", resp.text)
        return []
    results = []
    for item in resp.json().get('items', []):
        results.append({
            'title': item.get('title'),
            'link': item.get('link'),
            'snippet': item.get('snippet', '')
        })
    return results
