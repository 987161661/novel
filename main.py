import pandas as pd
import os
import jieba
import jieba.posseg as pseg
from snownlp import SnowNLP
from collections import Counter
import re
import numpy as np
from datetime import datetime, timedelta
from config import DATA_DIR, NOVELS_DIR
from spider import QidianSpider, JinjiangSpider
from db_utils import init_db, save_daily_stats, get_novel_history

class OpeningAnalyzer:
    """
    黄金开篇分析器：专门分析小说前三章的吸引力指标
    """
    def __init__(self):
        self.hooks_db = {
            "重生/穿越": ["重生", "前世", "穿越", "穿书", "上一世", "再活一世", "系统", "绑定"],
            "复仇/打脸": ["复仇", "偿命", "雪耻", "巴掌", "跪下", "后悔", "代价"],
            "婚恋/情感": ["离婚", "退婚", "渣男", "前夫", "白月光", "替身", "怀孕"],
            "悬疑/惊悚": ["尸体", "凶手", "血迹", "尖叫", "诡异", "死亡", "怪物"],
            "金手指/爽文": ["空间", "异能", "灵泉", "签到", "神医", "首富", "马甲"]
        }
        self.sensory_db = {
            "visual": ["看", "见", "红", "蓝", "白", "黑", "亮", "暗", "闪", "光", "影", "瞳", "眸", "视"],
            "auditory": ["听", "声", "响", "喊", "叫", "轰", "鸣", "音", "嗓", "吼", "语", "言"],
            "tactile": ["痛", "痒", "冷", "热", "温", "凉", "软", "硬", "滑", "糙", "触", "抚"]
        }
        self.dopamine_db = {
            "face_slapping": ["震惊", "没想到", "怎么可能", "跪下", "后悔", "巴掌", "傻眼", "目瞪口呆", "不可置信"],
            "sweet_pet": ["脸红", "心跳", "吻", "抱", "宠", "娇", "羞", "甜", "喜欢", "爱"],
            "gold_finger": ["叮", "奖励", "升级", "获得", "系统", "空间", "灵泉", "极品", "神器", "首富"]
        }
        
    def detect_hook(self, text):
        """检测开篇钩子类型"""
        scores = {k: 0 for k in self.hooks_db}
        for category, keywords in self.hooks_db.items():
            for kw in keywords:
                if kw in text:
                    scores[category] += 1
        
        # 返回得分最高的类型，如果没有明显特征则返回 None
        best_match = max(scores, key=scores.get)
        if scores[best_match] > 0:
            return best_match
        return "常规开局"

    def analyze_pacing(self, text):
        """分析节奏感：段落长度与对话密度"""
        paragraphs = [p for p in text.split('\n') if p.strip()]
        if not paragraphs:
            return 0, 0
            
        # 平均段落长度（字数）
        avg_para_len = sum(len(p) for p in paragraphs) / len(paragraphs)
        
        # 对话密度（引号出现的频率简单估算）
        quote_count = text.count('“') + text.count('”') + text.count('"')
        # 假设一对引号平均包裹 15 个字，计算对话大致占比（粗略估算）
        dialogue_ratio = min(1.0, (quote_count * 15) / len(text)) if len(text) > 0 else 0
        
        return avg_para_len, dialogue_ratio

    def calculate_conflict_score(self, text):
        """计算冲突指数（基于高能词汇）"""
        conflict_words = ["死", "杀", "血", "怒", "吼", "滚", "打", "痛", "恨", "哭", "惊", "炸"]
        count = sum(text.count(w) for w in conflict_words)
        # 归一化：每千字冲突词频率
        if len(text) == 0: return 0
        return (count / len(text)) * 1000

    def analyze_cliffhanger(self, chapter_texts):
        """分析断章（钩子）强度：检测每章结尾是否留有悬念"""
        if not chapter_texts:
            return 0.0
        
        suspense_markers = ["欲知后事", "且听下回", "突然", "竟然", "...", "？", "!", "是谁", "只见", "这时"]
        score = 0
        for text in chapter_texts:
            # 取最后 150 个字
            end_text = text[-150:] if len(text) > 150 else text
            
            # 基础分：问号或省略号结尾
            if end_text.strip().endswith("？") or end_text.strip().endswith("..."):
                score += 2
            elif end_text.strip().endswith("！"):
                score += 1
                
            # 关键词加分
            for marker in suspense_markers:
                if marker in end_text:
                    score += 1.5
                    
        return round(score / len(chapter_texts), 2) # 平均每章悬念分

    def analyze_sensory_immersion(self, text):
        """五感沉浸度分析"""
        if not text: return 0, {}
        
        total_len = len(text)
        counts = {k: 0 for k in self.sensory_db}
        
        for k, words in self.sensory_db.items():
            for w in words:
                counts[k] += text.count(w)
                
        # 每千字五感词数
        density = sum(counts.values()) / (total_len / 1000) if total_len > 0 else 0
        return round(density, 1), counts

    def analyze_dopamine_points(self, text):
        """多巴胺（爽点）密度分析"""
        if not text: return 0, {}
        
        total_len = len(text)
        counts = {k: 0 for k in self.dopamine_db}
        
        for k, words in self.dopamine_db.items():
            for w in words:
                counts[k] += text.count(w)
        
        # 每千字爽点词数
        density = sum(counts.values()) / (total_len / 1000) if total_len > 0 else 0
        return round(density, 1), counts

def download_chapters(spider, novel_info, max_chapters=3):
    """
    下载指定小说的前几章内容，并返回章节内容列表供分析
    """
    if not hasattr(spider, 'get_chapter_list'):
        return "", []
        
    print(f"   正在下载前 {max_chapters} 章: {novel_info['title']} ...")
    chapters = spider.get_chapter_list(novel_info['link'])
    
    if not chapters:
        print("   未找到章节列表。")
        return "", []
        
    full_text = ""
    chapter_data = [] # 存储每章的纯文本，用于精细分析
    
    # 限制下载章节数
    for i, chapter in enumerate(chapters[:max_chapters]):
        # print(f"      获取: {chapter['title']}") # 减少刷屏
        text = spider.get_chapter_content(chapter['url'])
        if text:
            full_text += f"\n\n=== {chapter['title']} ===\n\n"
            full_text += text
            chapter_data.append(text)
        else:
            full_text += f"\n\n=== {chapter['title']} (内容获取失败) ===\n\n"
            
    return full_text, chapter_data

def save_novels_content(novels, spider_map):
    """
    保存小说并进行黄金开篇分析
    """
    print(f"\n开始批量保存内容并进行【黄金开篇分析】...")
    analyzer = OpeningAnalyzer()
    
    # 用于统计分析结果
    stats = {
        "hooks": [],
        "pacings": [],
        "dialogues": [],
        "conflicts": [],
        "cliffhangers": [], # 新增
        "sensory_scores": [], # 新增
        "dopamine_scores": [] # 新增
    }
    
    count = 0
    # 为了演示效率，只深入分析前 10 本（实际使用可去掉切片）
    target_novels = novels[:10] 
    print(f"注：为快速生成报告，仅深入分析前 {len(target_novels)} 本小说的正文...")
    
    for novel in target_novels:
        try:
            filename = f"{novel['title']}_{novel['author']}.txt"
            # 简单清理文件名
            filename = re.sub(r'[\\/*?:"<>|]', "", filename)
            filepath = os.path.join(NOVELS_DIR, filename)
            
            spider = spider_map.get(novel['platform'])
            
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(f"【书名】{novel['title']}\n")
                f.write(f"【简介】{novel['intro']}\n")
                f.write("-" * 30 + "\n")
                
                if spider:
                    # 下载前3章
                    full_text, chapter_data = download_chapters(spider, novel, max_chapters=3)
                    
                    if chapter_data:
                        # === 进行开篇分析 ===
                        combined_text = "".join(chapter_data)
                        
                        # 1. 钩子识别
                        hook_type = analyzer.detect_hook(chapter_data[0]) # 主要看第一章
                        stats['hooks'].append(hook_type)
                        
                        # 2. 节奏感
                        avg_para_len, dial_ratio = analyzer.analyze_pacing(combined_text)
                        stats['pacings'].append(avg_para_len)
                        stats['dialogues'].append(dial_ratio)
                        
                        # 3. 冲突指数
                        conflict_score = analyzer.calculate_conflict_score(combined_text)
                        stats['conflicts'].append(conflict_score)
                        
                        # 4. 断章狗指数 (新)
                        cliff_score = analyzer.analyze_cliffhanger(chapter_data)
                        stats['cliffhangers'].append(cliff_score)
                        
                        # 5. 沉浸感 (新)
                        sensory_score, sensory_details = analyzer.analyze_sensory_immersion(combined_text)
                        stats['sensory_scores'].append(sensory_score)
                        
                        # 6. 多巴胺密度 (新)
                        dopamine_score, dopamine_details = analyzer.analyze_dopamine_points(combined_text)
                        stats['dopamine_scores'].append(dopamine_score)
                        
                        # 写入分析结果到文件头
                        f.write("【黄金开篇体检报告】\n")
                        f.write(f"1. 开篇套路: {hook_type}\n")
                        f.write(f"2. 节奏指数: 平均段落 {int(avg_para_len)} 字 (越低越快)\n")
                        f.write(f"3. 对话密度: {int(dial_ratio*100)}% (越高越像剧本)\n")
                        f.write(f"4. 冲突热度: {conflict_score:.1f} (基准线约 5.0)\n")
                        f.write(f"5. 断章指数: {cliff_score} (钩子强度)\n")
                        f.write(f"6. 沉浸指数: {sensory_score} (五感词密度)\n")
                        f.write(f"7. 爽点密度: {dopamine_score} (多巴胺词密度)\n")
                        f.write("-" * 30 + "\n")
                        
                        f.write("【正文试读】\n")
                        f.write(full_text)
                    else:
                         f.write("注：未获取到正文内容。\n")
            
            count += 1
        except Exception as e:
            print(f"处理 {novel.get('title', '未知')} 失败: {e}")
            
    print(f"成功分析并保存 {count} 本小说。")
    return stats

def print_opening_report(stats):
    print("\n=== 黄金开篇分析报告 (基于 Top 10) ===")
    if not stats['hooks']:
        print("无足够数据生成报告")
        return
        
    print("1. 爆款开篇套路分布:")
    for hook, count in Counter(stats['hooks']).most_common():
        print(f"   - {hook}: {count} 本")
        
    avg_para = sum(stats['pacings']) / len(stats['pacings'])
    print(f"\n2. 黄金节奏感 (平均段落长度):")
    print(f"   - {int(avg_para)} 字/段")
    if avg_para < 50:
        print("   -> 极速流 (适合手机快速阅读)")
    elif avg_para < 100:
        print("   -> 标准网文节奏")
    else:
        print("   -> 传统/慢热风格")
        
    avg_conf = sum(stats['conflicts']) / len(stats['conflicts'])
    print(f"\n3. 开篇冲突烈度 (平均): {avg_conf:.1f}")
    if avg_conf > 8:
        print("   -> 开局即高潮，矛盾极度激烈")
    else:
        print("   -> 铺垫为主，娓娓道来")

    # 新增指标报告
    avg_cliff = sum(stats['cliffhangers']) / len(stats['cliffhangers'])
    print(f"\n4. 断章狗指数 (平均): {avg_cliff:.1f}")
    print("   -> 分值越高，章节末尾悬念越强")
    
    avg_sensory = sum(stats['sensory_scores']) / len(stats['sensory_scores'])
    print(f"\n5. 沉浸感指数 (五感词密度): {avg_sensory:.1f}")
    
    avg_dopamine = sum(stats['dopamine_scores']) / len(stats['dopamine_scores'])
    print(f"\n6. 爽点密度 (多巴胺词密度): {avg_dopamine:.1f}")
    if avg_dopamine > 10:
        print("   -> 高能预警：爽文含量极高！")
    elif avg_dopamine > 5:
        print("   -> 正常商业文水准")
    else:
        print("   -> 可能偏平淡或慢热")

def analyze_market(df):
    print("\n=== 市场分析报告 ===")
    if df.empty:
        print("无数据可分析")
        return

    print("1. 题材分布 (Top 5):")
    if 'category' in df.columns:
        print(df['category'].value_counts().head(5))
    
    print("\n2. 状态分布:")
    if 'status' in df.columns:
        print(df['status'].value_counts())

    print("\n3. 热门标题关键词 (Top 10) - 借鉴笔灵AI'爆款拆解'思路:")
    if 'title' in df.columns:
        all_titles = "".join(df['title'].tolist())
        words = jieba.cut(all_titles)
        keywords = [w for w in words if len(w) > 1]
        word_counts = Counter(keywords)
        common_words = word_counts.most_common(10)
        for word, count in common_words:
            print(f"   - {word}: {count} 次")
            
    # 新增：借鉴笔灵AI的“人物设定”与“素材库”概念
    print("\n4. 热门人设与元素挖掘 (基于简介分析):")
    if 'intro' in df.columns:
        all_intros = "".join(df['intro'].dropna().tolist())
        # 使用 jieba 词性标注提取 名词(n) 和 形容词(a)
        # 这种方式能挖掘出诸如 "将军"(n), "病弱"(a), "反派"(n) 等人设标签
        words = pseg.cut(all_intros)
        
        roles = []
        traits = []
        
        for word, flag in words:
            if len(word) < 2: continue
            if flag.startswith('n'): # 名词，可能是身份
                roles.append(word)
            elif flag.startswith('a'): # 形容词，可能是特质
                traits.append(word)
                
        print("   [热门身份/职业]")
        for word, count in Counter(roles).most_common(8):
            print(f"   - {word}: {count} 次")
            
        print("   [热门特质/风格]")
        for word, count in Counter(traits).most_common(8):
            print(f"   - {word}: {count} 次")

    # 新增：借鉴笔灵AI的“情绪/爽点”分析
    print("\n5. 市场情绪偏好 (基于简介情感分析):")
    if 'intro' in df.columns:
        sentiments = []
        for intro in df['intro'].dropna():
            if len(intro) > 5:
                try:
                    s = SnowNLP(intro)
                    sentiments.append(s.sentiments)
                except:
                    continue
        
        if sentiments:
            avg_sentiment = sum(sentiments) / len(sentiments)
            print(f"   平均情感分值: {avg_sentiment:.2f} (0=极度悲伤/负面, 1=极度开心/正面)")
            if avg_sentiment > 0.6:
                print("   -> 结论: 当前市场偏向【轻松、爽文、甜宠】风格")
            elif avg_sentiment < 0.4:
                print("   -> 结论: 当前市场偏向【虐恋、正剧、冲突强】风格")
            else:
                print("   -> 结论: 当前市场风格较为【中性、复杂】")
                
    print("\n6. 热门作者 (Top 5):")
    if 'author' in df.columns:
         print(df['author'].value_counts().head(5))

    # 新增：WNP-QPS v1.0 算法展示
    predict_novel_success(df)

def analyze_trend_and_predict(novel_info):
    """
    单书趋势分析与预测 (基于历史数据)
    """
    link = novel_info['link']
    history = get_novel_history(link)
    
    # --- 模拟数据生成 (仅用于演示效果，真实运行请注释掉此块) ---
    # 如果历史数据少于3天，我们伪造过去7天的数据来展示拟合功能
    if len(history) < 3:
        current_fav = novel_info.get('total_favorites', 0)
        history = []
        for i in range(7, 0, -1):
            date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
            # 模拟一个线性增长 + 随机波动
            mock_fav = int(current_fav * (1 - i * 0.05) * np.random.uniform(0.95, 1.05))
            history.append((date, mock_fav, 0, 0))
        # 加上今天
        history.append((datetime.now().strftime("%Y-%m-%d"), current_fav, 0, 0))
    # -----------------------------------------------------

    if len(history) < 2:
        return "数据不足，无法拟合"
        
    dates = [h[0] for h in history]
    favs = [h[1] for h in history]
    
    # 简单的线性回归拟合: y = kx + b
    # 将日期转换为天数索引
    x = np.arange(len(favs))
    y = np.array(favs)
    
    # 拟合
    z = np.polyfit(x, y, 1)
    p = np.poly1d(z)
    
    slope = z[0] # 斜率，代表日均增长量
    
    # 预测未来 7 天
    future_x = len(favs) + 7
    predicted_fav = int(p(future_x))
    
    trend_desc = ""
    if slope > 500:
        trend_desc = "🔥 爆款飞升"
    elif slope > 100:
        trend_desc = "📈 稳步上涨"
    elif slope > 0:
        trend_desc = "🐢 缓慢积累"
    else:
        trend_desc = "📉 停滞/下滑"
        
    return {
        'slope': slope,
        'trend_desc': trend_desc,
        'predicted_fav_7days': predicted_fav,
        'history_len': len(history)
    }

def predict_novel_success(df):
    """
    网络文学流行度量化预测系统 (WNP-QPS) v2.0
    包含：多因子潜力评估 + 历史趋势拟合
    """
    print("\n=== 爆火潜力预测 (WNP-QPS v2.0) ===")
    
    required_cols = ['title', 'total_favorites', 'novel_score', 'nutrient_count', 'word_count']
    if not all(col in df.columns for col in required_cols):
        print("缺少核心数值数据，跳过预测。")
        return

    df = df.copy()
    for col in required_cols[1:]:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

    # 1. 效能分析 (静态)
    df['efficiency'] = df.apply(lambda row: row['total_favorites'] / (row['word_count'] if row['word_count'] > 0 else 1) * 10000, axis=1)
    
    print("1. [静态评估] 最具潜力新星 (收藏/万字效能 Top 5):")
    top_efficiency = df.sort_values(by='efficiency', ascending=False).head(5)
    for _, row in top_efficiency.iterrows():
        print(f"   - 《{row['title']}》: 效能 {int(row['efficiency'])}")

    # 2. 趋势拟合 (动态 - 模拟历史数据)
    print("\n2. [动态预测] 热门作品未来走势 (基于拟合):")
    print("   (注：演示模式下使用模拟历史数据)")
    
    # 选取热度最高的 5 本进行趋势预测
    top_novels = df.sort_values(by='total_favorites', ascending=False).head(5)
    
    for _, row in top_novels.iterrows():
        prediction = analyze_trend_and_predict(row)
        
        if isinstance(prediction, dict):
            print(f"   - 《{row['title']}》 ({row['status']})")
            print(f"     当前收藏: {int(row['total_favorites'])}")
            print(f"     增长趋势: {prediction['trend_desc']} (日均 +{int(prediction['slope'])})")
            print(f"     7天后预测: {prediction['predicted_fav_7days']} (样本数: {prediction['history_len']}天)")
            print("     --------------------")

def main():
    print("=== 小说市场分析软件 v2.0 ===")
    
    # 初始化数据库
    init_db()
    
    print("正在初始化爬虫...")
    
    # 1. 实例化爬虫
    jj_spider = JinjiangSpider()
    spiders = [jj_spider]
    
    # 建立 平台名 -> 爬虫实例 的映射
    spider_map = {
        "晋江文学城": jj_spider
    }
    
    all_data = []
    
    # 2. 运行爬虫
    for spider in spiders:
        data = spider.run(max_pages=1)
        all_data.extend(data)
    
    if not all_data:
        print("\n未获取到任何数据。")
        return

    # 3. 数据持久化 (存入 SQLite)
    save_daily_stats(all_data)

    # 4. 数据分析
    df = pd.DataFrame(all_data)
    csv_path = os.path.join(DATA_DIR, "market_analysis.csv")
    try:
        df.to_csv(csv_path, index=False, encoding='utf-8-sig')
        analyze_market(df)
    except Exception as e:
        print(f"\n保存 CSV 失败: {e}")
    
    # 5. 爆火预测 (含历史拟合)
    predict_novel_success(df)
    
    # 6. 保存内容与开篇分析
    stats = save_novels_content(all_data, spider_map)
    print_opening_report(stats)
    
    print("\n任务全部完成！")

if __name__ == "__main__":
    main()
