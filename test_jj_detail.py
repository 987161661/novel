import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent

ua = UserAgent()
headers = {
    "User-Agent": ua.random,
}

# Example novel from previous run
url = "http://www.jjwxc.net/onebook.php?novelid=10351528"

try:
    print(f"Fetching {url}...")
    response = requests.get(url, headers=headers, timeout=10)
    response.encoding = 'gbk' # Jinjiang uses GBK
    
    if response.status_code == 200:
        soup = BeautifulSoup(response.text, 'lxml')
        
        # 1. Parse Metadata Details (Tag, Word Count, etc.)
        print("--- Metadata ---")
        # Try to find specific metadata fields
        # Jinjiang structure is table-based.
        
        # 2. Parse Chapter List
        print("\n--- Chapter List ---")
        # Chapters are usually in a table with id 'oneboolt' or similar, or just trs with class
        # Look for links that contain 'onebook.php?novelid=...&chapterid=...'
        
        chapter_links = soup.select('a[href*="chapterid="]')
        print(f"Found {len(chapter_links)} potential chapter links.")
        
        for link in chapter_links[:5]:
            print(f"Text: {link.get_text().strip()}")
            print(f"URL: {link['href']}")
            
        # 3. Test fetching one chapter
        if chapter_links:
            first_chapter_url = chapter_links[0]['href']
            if not first_chapter_url.startswith('http'):
                first_chapter_url = "http://www.jjwxc.net/" + first_chapter_url
                
            print(f"\nFetching chapter: {first_chapter_url}")
            c_resp = requests.get(first_chapter_url, headers=headers, timeout=10)
            c_resp.encoding = 'gbk'
            c_soup = BeautifulSoup(c_resp.text, 'lxml')
            
            # Content is usually in a div with class 'noveltext'
            with open("jj_chapter_debug.html", "w", encoding="utf-8") as f:
                f.write(c_resp.text)
            print("Saved chapter HTML to jj_chapter_debug.html")

            content_div = c_soup.select_one('.noveltext')
            if content_div:
                # Remove scripts and divs inside
                for s in content_div(['script', 'div']):
                    s.decompose()
                text = content_div.get_text("\n", strip=True)
                print(f"Content Preview (First 200 chars):\n{text[:200]}")
            else:
                print("Could not find content div.")

    else:
        print(f"Failed with status {response.status_code}")

except Exception as e:
    print(f"Error: {e}")
