import requests
from bs4 import BeautifulSoup
import time
import os
import random
import re
from config import HEADERS, NOVELS_DIR

class BaseSpider:
    def __init__(self, platform_name):
        self.platform_name = platform_name
        self.session = requests.Session()
        # 初始化访问主页，获取 cookie
        try:
            self.session.get("https://www.qidian.com/", headers=HEADERS, timeout=10)
        except:
            pass
        
    def fetch_page(self, url):
        try:
            # 随机延迟，模拟人类行为，避免触发反爬
            time.sleep(random.uniform(1.0, 2.0))
            response = self.session.get(url, headers=HEADERS, timeout=10)
            if response.status_code == 200:
                return response.text
            else:
                print(f"[{self.platform_name}] 请求失败 Code: {response.status_code} URL: {url}")
                # 调试用：打印少量响应内容看看是什么
                # print(response.text[:200]) 
            return None
        except Exception as e:
            print(f"[{self.platform_name}] 请求异常: {e}")
            return None

class JinjiangSpider(BaseSpider):
    def __init__(self):
        super().__init__("晋江文学城")
        # 晋江月榜
        self.base_url = "http://www.jjwxc.net/topten.php?orderstr=3"
    
    def parse(self, html):
        novels = []
        if not html:
            return novels
            
        soup = BeautifulSoup(html, 'lxml')
        # 查找所有行
        rows = soup.select('table tr')
        
        for row in rows:
            try:
                cols = row.select('td')
                if len(cols) < 5:
                    continue
                    
                # 检查是否有小说链接，确认是有效行
                title_link = row.select_one('a[href*="onebook.php"]')
                if not title_link:
                    continue
                    
                title = title_link.text.strip()
                link = "http://www.jjwxc.net/" + title_link['href']
                
                # 作者
                author_link = row.select_one('a[href*="oneauthor.php"]')
                author = author_link.text.strip() if author_link else "未知"
                
                # 提取其他信息 (根据前面的列分析)
                # Col 0: Rank, Col 1: Author, Col 2: Title, Col 3: Category, Col 4: Status
                # 注意：BeautifulSoup select('td') 得到的列表顺序是准确的
                
                category = cols[3].text.strip()
                status = cols[4].text.strip()
                
                # 简介 (列表页没有，暂时留空或标记)
                # 尝试从title的title属性获取简介（如果存在）
                # 某些列表页的链接悬停会有简介
                intro = "详情请访问原链接查看（列表页未提供简介）"
                if title_link.has_attr('title'):
                     intro = title_link['title']
                
                novels.append({
                    'platform': self.platform_name,
                    'title': title,
                    'author': author,
                    'category': category,
                    'status': status,
                    'link': link,
                    'intro': intro
                })
            except Exception as e:
                continue
                
        return novels

    def get_novel_details(self, novel_url):
        """
        进入详情页获取真正的简介及核心数值数据
        """
        details = {
            'intro': "未找到简介内容",
            'novel_score': 0,
            'total_favorites': 0,
            'nutrient_count': 0,
            'comment_count': 0,
            'word_count': 0
        }
        
        try:
            # 随机延迟
            time.sleep(random.uniform(0.5, 1.0))
            response = self.session.get(novel_url, headers=HEADERS, timeout=10)
            response.encoding = 'gbk'
            if response.status_code != 200:
                details['intro'] = "获取详情页失败"
                return details
                
            soup = BeautifulSoup(response.text, 'lxml')
            full_text = soup.get_text()
            
            # 1. 获取简介
            # 晋江详情页简介通常在 smallreadbody 或 novelintro 中
            intro_div = soup.select_one('#novelintro')
            if intro_div:
                details['intro'] = intro_div.get_text('\n', strip=True)
            else:
                small_read = soup.select_one('.smallreadbody')
                if small_read:
                    details['intro'] = small_read.get_text('\n', strip=True)
            
            # 2. 正则提取核心数值
            # 常见格式: 文章积分：123,456,789
            score_match = re.search(r'文章积分[：:]\s*([\d,]+)', full_text)
            if score_match:
                details['novel_score'] = int(score_match.group(1).replace(',', ''))
                
            # 常见格式: 当前被收藏数：12345
            fav_match = re.search(r'当前被收藏数[：:]\s*([\d,]+)', full_text)
            if fav_match:
                details['total_favorites'] = int(fav_match.group(1).replace(',', ''))
                
            # 常见格式: 营养液数：12345
            nut_match = re.search(r'营养液数[：:]\s*([\d,]+)', full_text)
            if nut_match:
                details['nutrient_count'] = int(nut_match.group(1).replace(',', ''))
                
            # 常见格式: 文章进度：完结 全文字数：12345字
            # 或者只是简单的 全文字数：...
            word_match = re.search(r'全文字数[：:]\s*([\d,]+)', full_text)
            if word_match:
                details['word_count'] = int(word_match.group(1).replace(',', ''))
                
        except Exception as e:
            print(f"   获取详情出错: {e}")
            details['intro'] = f"获取出错: {e}"
            
        return details

    def run(self, max_pages=1):
        # 晋江榜单通常是单页长列表，或者通过参数分页
        # 这里为了演示简单，只抓取主榜单页
        all_data = []
        print(f"正在启动 {self.platform_name} 爬虫...")
        
        # 晋江使用GBK编码，fetch_page需要处理
        url = self.base_url
        print(f"-> 正在抓取: {url}")
        
        try:
            response = self.session.get(url, headers=HEADERS, timeout=10)
            response.encoding = 'gbk' # 关键：设置编码
            if response.status_code == 200:
                html = response.text
                data = self.parse(html)
                
                # 进一步获取详情页数据 (为了分析准确性)
                # 注意：这会显著增加请求耗时，为了演示效果，只获取前10本的详细数据
                target_count = 10
                print(f"   正在深入挖掘前 {target_count} 本小说的核心数据 (积分/收藏/营养液)...")
                
                for i, novel in enumerate(data[:target_count]):
                    print(f"      [{i+1}/{target_count}] 深度抓取: {novel['title']}")
                    details = self.get_novel_details(novel['link'])
                    
                    # 合并数据
                    novel.update(details)
                    
                if data:
                    all_data.extend(data)
                    print(f"   成功解析 {len(data)} 本小说")
                else:
                    print("   未解析到数据。")
            else:
                 print(f"[{self.platform_name}] 请求失败 Code: {response.status_code}")
        except Exception as e:
            print(f"[{self.platform_name}] 请求异常: {e}")
            
        return all_data

    def get_chapter_list(self, novel_url):
        print(f"   Fetching chapter list from {novel_url}")
        try:
            response = self.session.get(novel_url, headers=HEADERS, timeout=10)
            response.encoding = 'gbk'
            if response.status_code != 200:
                print(f"   Failed to fetch chapter list. Code: {response.status_code}")
                return []
            
            soup = BeautifulSoup(response.text, 'lxml')
            chapters = []
            # Jinjiang chapter links usually contain 'chapterid='
            chapter_links = soup.select('a[href*="chapterid="]')
            
            for link in chapter_links:
                try:
                    chapter_title = link.text.strip()
                    chapter_url = link['href']
                    if not chapter_url.startswith('http'):
                        chapter_url = "http://www.jjwxc.net/" + chapter_url
                    
                    chapters.append({
                        'title': chapter_title,
                        'url': chapter_url
                    })
                except:
                    continue
            return chapters
        except Exception as e:
            print(f"   Error fetching chapter list: {e}")
            return []

    def get_chapter_content(self, chapter_url):
        try:
            time.sleep(random.uniform(0.5, 1.5)) 
            response = self.session.get(chapter_url, headers=HEADERS, timeout=10)
            response.encoding = 'gbk'
            if response.status_code != 200:
                return None
                
            soup = BeautifulSoup(response.text, 'lxml')
            
            # Attempt to find the content div using the class and style hints
            # Strategy 1: Find div with class 'novelbody'
            content_div = soup.select_one('.novelbody')
            
            if content_div:
                # Strategy 1.1: Look for the inner div which usually holds the text
                # It often has style="cursor: default..."
                inner_div = content_div.find('div', style=lambda s: s and 'cursor' in s)
                if inner_div:
                    return inner_div.get_text('\n', strip=True)
                
                # Fallback: just return all text in novelbody
                return content_div.get_text('\n', strip=True)
            
            return "Content not found with standard selectors."
        except Exception as e:
            print(f"   Error fetching chapter content: {e}")
            return None

class QidianSpider(BaseSpider):
    def __init__(self):
        super().__init__("起点中文网")
        # 起点月票榜 URL
        self.base_url = "https://www.qidian.com/rank/yuepiao/"
    
    def parse(self, html):
        novels = []
        if not html:
            return novels
            
        soup = BeautifulSoup(html, 'lxml')
        # 注意：网站结构可能会变动，这里使用当前常见的CSS选择器
        book_list = soup.select('.book-img-text ul li')
        
        # 备用选择器
        if not book_list:
             book_list = soup.select('#rank-view-list li')

        for book in book_list:
            try:
                # 提取书名和链接
                title_tag = book.select_one('.book-mid-info h2 a')
                if not title_tag: continue
                
                title = title_tag.text.strip()
                # 处理相对链接
                href = title_tag['href']
                if href.startswith('//'):
                    link = "https:" + href
                else:
                    link = href
                
                # 提取作者
                author_tag = book.select_one('.author a.name')
                author = author_tag.text.strip() if author_tag else "未知"
                
                # 提取分类
                category_tags = book.select('.author a')
                category = category_tags[1].text.strip() if len(category_tags) > 1 else "未知"
                
                # 提取状态（连载/完本）
                status_tag = book.select_one('.author span')
                status = status_tag.text.strip() if status_tag else "未知"
                
                # 提取简介
                intro_tag = book.select_one('.intro')
                intro = intro_tag.text.strip() if intro_tag else "暂无简介"
                
                novels.append({
                    'platform': self.platform_name,
                    'title': title,
                    'author': author,
                    'category': category,
                    'status': status,
                    'link': link,
                    'intro': intro
                })
            except Exception as e:
                # 忽略解析错误的单条目
                continue
        return novels

    def run(self, max_pages=1):
        all_data = []
        print(f"正在启动 {self.platform_name} 爬虫...")
        for page in range(1, max_pages + 1):
            url = f"{self.base_url}page{page}/"
            print(f"-> 正在抓取第 {page} 页: {url}")
            html = self.fetch_page(url)
            data = self.parse(html)
            if data:
                all_data.extend(data)
                print(f"   成功解析 {len(data)} 本小说")
            else:
                print("   未解析到数据，可能页面结构已变更或触发反爬。")
        return all_data