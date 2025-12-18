import requests
from fake_useragent import UserAgent
from bs4 import BeautifulSoup

ua = UserAgent()
headers = {
    "User-Agent": ua.random,
}

url = "http://www.jjwxc.net/topten.php?orderstr=3"
try:
    response = requests.get(url, headers=headers, timeout=10)
    response.encoding = 'gbk'
    if response.status_code == 200:
        soup = BeautifulSoup(response.text, 'lxml')
        rows = soup.select('table tr')
        for row in rows[:20]:
            links = row.select('a')
            if links and 'onebook.php' in str(links):
                # Print all cells in this row
                cols = row.select('td')
                print(f"Row has {len(cols)} columns")
                for i, col in enumerate(cols):
                    print(f"Col {i}: {col.get_text().strip()}")
                break
except Exception as e:
    print(f"Error: {e}")
