#!/usr/bin/env python3
"""
生命科学前沿周报 - 每日扫描脚本
每天运行，抓取所有 RSS 源，存入索引

用法：
  python3 scripts/daily-scan.py              # 正常扫描
  python3 scripts/daily-scan.py --alert      # 扫描并检查强信号（实时告警）
"""

import json
import hashlib
import feedparser
import sys
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
import re

# 路径配置
SCRIPT_DIR = Path(__file__).parent
PROJECT_DIR = SCRIPT_DIR.parent
CONFIG_FILE = PROJECT_DIR / "config" / "SOURCES.json"
INDEX_DIR = PROJECT_DIR / "index"

def load_config():
    """加载配置"""
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def get_today_index_file():
    """获取今日索引文件路径"""
    today = datetime.now().strftime("%Y-%m-%d")
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    return INDEX_DIR / f"{today}.json"

def load_today_index():
    """加载今日索引"""
    index_file = get_today_index_file()
    if index_file.exists():
        with open(index_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"date": datetime.now().strftime("%Y-%m-%d"), "articles": [], "seen_ids": []}

def save_today_index(index_data):
    """保存今日索引"""
    index_file = get_today_index_file()
    with open(index_file, 'w', encoding='utf-8') as f:
        json.dump(index_data, f, ensure_ascii=False, indent=2)

def article_id(article):
    """生成文章唯一ID"""
    text = f"{article.get('title', '')}{article.get('link', '')}"
    return hashlib.md5(text.encode()).hexdigest()[:12]

def detect_domain(title, summary, config):
    """检测文章所属领域"""
    text = f"{title} {summary}".lower()
    domains = config.get("domains", {})
    
    matched = []
    for domain_id, domain_config in domains.items():
        score = 0
        # 高权重关键词
        for kw in domain_config.get("keywords_high", []):
            if kw.lower() in text:
                score += 3
        # 中权重关键词
        for kw in domain_config.get("keywords_medium", []):
            if kw.lower() in text:
                score += 1
        
        if score > 0:
            matched.append((domain_id, score))
    
    # 返回得分最高的领域
    if matched:
        matched.sort(key=lambda x: -x[1])
        return matched[0][0]
    return "general"

def check_strong_signal(title, summary, config):
    """检查是否包含强信号"""
    text = f"{title} {summary}".lower()
    patterns = config.get("strong_signals", {}).get("patterns", [])
    
    for pattern in patterns:
        if pattern.lower() in text:
            return True, pattern
    return False, None

def check_key_researcher(title, summary, authors, config):
    """检查是否有关键研究者"""
    text = f"{title} {summary} {authors}".lower()
    all_researchers = []
    for researchers in config.get("key_researchers", {}).values():
        all_researchers.extend(researchers)
    
    for researcher in all_researchers:
        if researcher.lower() in text:
            return True, researcher
    return False, None

def calculate_score(article, source_weight, config):
    """计算文章得分"""
    title = article.get("title", "")
    summary = article.get("summary", "")
    text = f"{title} {summary}".lower()
    
    # 基础分
    score = source_weight * 10
    
    # 强信号检测
    is_strong, signal = check_strong_signal(title, summary, config)
    if is_strong:
        score += 50
    
    # 关键词加分
    for domain_config in config.get("domains", {}).values():
        for kw in domain_config.get("keywords_high", []):
            if kw.lower() in text:
                score += 15
        for kw in domain_config.get("keywords_medium", []):
            if kw.lower() in text:
                score += 5
    
    # 关键研究者加分
    has_key, researcher = check_key_researcher(title, summary, "", config)
    if has_key:
        score += 20
    
    return score

def parse_feed(feed_config, source_weight, config):
    """解析单个 RSS feed"""
    articles = []
    try:
        feed = feedparser.parse(feed_config["url"])
        
        for entry in feed.entries[:50]:  # 每个源最多取50条
            title = entry.get("title", "")
            link = entry.get("link", "")
            summary = entry.get("summary", entry.get("description", ""))[:1000]
            published = entry.get("published", entry.get("updated", ""))
            authors = entry.get("author", "")
            
            # 检测领域
            domain = detect_domain(title, summary, config)
            
            # 计算得分
            score = calculate_score({"title": title, "summary": summary}, source_weight, config)
            
            # 强信号检测
            is_strong, signal = check_strong_signal(title, summary, config)
            
            # 关键研究者
            has_key_researcher, researcher = check_key_researcher(title, summary, authors, config)
            
            articles.append({
                "id": article_id({"title": title, "link": link}),
                "title": title,
                "link": link,
                "summary": summary[:500],
                "published": published,
                "source": feed_config["name"],
                "source_weight": source_weight,
                "domain": domain,
                "score": score,
                "is_strong_signal": is_strong,
                "strong_signal": signal,
                "has_key_researcher": has_key_researcher,
                "key_researcher": researcher,
                "scanned_at": datetime.now().isoformat()
            })
            
    except Exception as e:
        print(f"  ⚠️ Error parsing {feed_config['name']}: {e}")
    
    return articles

def send_telegram_alert(message):
    """发送 Telegram 告警"""
    try:
        subprocess.run(
            ["openclaw", "message", "send",
             "--channel", "telegram",
             "--target", "8548089012",
             "--message", message],
            capture_output=True,
            timeout=30
        )
    except Exception as e:
        print(f"  ⚠️ Telegram alert failed: {e}")

def main():
    check_alert = "--alert" in sys.argv
    
    print(f"🧬 生命科学前沿扫描 - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 50)
    
    # 加载配置和索引
    config = load_config()
    index = load_today_index()
    seen_ids = set(index.get("seen_ids", []))
    
    new_articles = []
    strong_signals = []
    
    # 遍历所有 tier
    for tier_id, tier_config in config.get("sources", {}).items():
        weight = tier_config.get("weight", 1)
        feeds = tier_config.get("feeds", [])
        
        print(f"\n📡 {tier_id} (weight={weight}): {len(feeds)} feeds")
        
        for feed in feeds:
            articles = parse_feed(feed, weight, config)
            
            # 过滤已见文章
            for article in articles:
                if article["id"] not in seen_ids:
                    new_articles.append(article)
                    seen_ids.add(article["id"])
                    
                    # 收集强信号
                    if article["is_strong_signal"]:
                        strong_signals.append(article)
            
            print(f"  ✓ {feed['name']}: {len(articles)} articles")
    
    # 更新索引
    index["articles"].extend(new_articles)
    index["seen_ids"] = list(seen_ids)
    index["last_scan"] = datetime.now().isoformat()
    save_today_index(index)
    
    print(f"\n📊 扫描完成")
    print(f"  - 新增文章: {len(new_articles)}")
    print(f"  - 强信号: {len(strong_signals)}")
    print(f"  - 索引总数: {len(index['articles'])}")
    
    # 强信号实时告警
    if check_alert and strong_signals:
        print(f"\n🚨 发送强信号告警...")
        for article in strong_signals[:3]:  # 最多告警3条
            alert_msg = f"""🚨 生命科学强信号

📰 {article['title'][:100]}

📍 来源: {article['source']}
🏷️ 领域: {config['domains'].get(article['domain'], {}).get('name', article['domain'])}
⚡ 信号: {article.get('strong_signal', 'N/A')}

🔗 {article['link']}"""
            send_telegram_alert(alert_msg)
            print(f"  ✓ 告警: {article['title'][:50]}...")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
