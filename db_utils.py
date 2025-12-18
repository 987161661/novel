import sqlite3
import os
from datetime import datetime
from config import DATA_DIR

DB_PATH = os.path.join(DATA_DIR, "novel_data.db")

def init_db():
    """初始化数据库表结构"""
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 小说基础信息表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS novels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        author TEXT,
        platform TEXT,
        link TEXT UNIQUE,
        category TEXT,
        intro TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # 历史数据记录表 (用于时序分析)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS daily_stats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        novel_link TEXT,
        record_date DATE,
        favorites INTEGER,
        score INTEGER,
        nutrient INTEGER,
        word_count INTEGER,
        UNIQUE(novel_link, record_date)
    )
    ''')
    
    conn.commit()
    conn.close()

def save_daily_stats(novels_data):
    """保存每日抓取的快照数据"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    today = datetime.now().strftime("%Y-%m-%d")
    
    for novel in novels_data:
        # 1. 更新或插入小说基础信息
        try:
            cursor.execute('''
            INSERT OR IGNORE INTO novels (title, author, platform, link, category, intro)
            VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                novel.get('title'), 
                novel.get('author'), 
                novel.get('platform'), 
                novel.get('link'),
                novel.get('category'),
                novel.get('intro')
            ))
            
            # 2. 插入每日统计数据
            # 如果同一天已经跑过，则更新数据 (REPLACE)
            cursor.execute('''
            INSERT OR REPLACE INTO daily_stats 
            (novel_link, record_date, favorites, score, nutrient, word_count)
            VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                novel.get('link'),
                today,
                novel.get('total_favorites', 0),
                novel.get('novel_score', 0),
                novel.get('nutrient_count', 0),
                novel.get('word_count', 0)
            ))
            
        except Exception as e:
            print(f"DB Error saving {novel.get('title')}: {e}")
            
    conn.commit()
    conn.close()
    print(f"数据库更新完成: {DB_PATH}")

def get_novel_history(link):
    """获取指定小说的历史数据，用于拟合"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT record_date, favorites, score, word_count 
    FROM daily_stats 
    WHERE novel_link = ? 
    ORDER BY record_date ASC
    ''', (link,))
    
    data = cursor.fetchall()
    conn.close()
    return data
