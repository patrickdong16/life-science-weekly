#!/usr/bin/env python3
"""
生命科学前沿周报 - 周报生成脚本
周五晚运行，从本周索引中筛选 Top 文章，生成周报

用法：
  python3 scripts/weekly-digest.py              # 生成周报
  python3 scripts/weekly-digest.py --dry-run    # 预览不发送
  python3 scripts/weekly-digest.py --send       # 生成并发送
"""

import json
import sys
import subprocess
import os
from datetime import datetime, timedelta
from pathlib import Path

# 路径配置
SCRIPT_DIR = Path(__file__).parent
PROJECT_DIR = SCRIPT_DIR.parent
WORKSPACE_DIR = PROJECT_DIR.parent
CONFIG_FILE = PROJECT_DIR / "config" / "SOURCES.json"
INDEX_DIR = PROJECT_DIR / "index"
REPORTS_DIR = PROJECT_DIR / "reports"

# OpenAI API
OPENAI_KEY_FILE = WORKSPACE_DIR / ".config" / "api_keys" / "openai"

def load_config():
    """加载配置"""
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def get_week_articles():
    """获取本周所有文章"""
    articles = []
    today = datetime.now()
    
    # 扫描过去 7 天的索引
    for i in range(7):
        date = today - timedelta(days=i)
        index_file = INDEX_DIR / f"{date.strftime('%Y-%m-%d')}.json"
        
        if index_file.exists():
            with open(index_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                articles.extend(data.get("articles", []))
    
    return articles

def select_top_articles(articles, config, max_per_domain=5, total_max=15):
    """筛选 Top 文章"""
    # 按领域分组
    by_domain = {}
    for article in articles:
        domain = article.get("domain", "general")
        if domain not in by_domain:
            by_domain[domain] = []
        by_domain[domain].append(article)
    
    # 每个领域按分数排序
    for domain in by_domain:
        by_domain[domain].sort(key=lambda x: -x.get("score", 0))
    
    # 选择 top 文章
    selected = []
    domains_order = ["aging", "bci", "medical", "biotech", "general"]
    
    # 第一轮：每个领域至少选 2 篇
    for domain in domains_order:
        if domain in by_domain:
            for article in by_domain[domain][:2]:
                if article not in selected:
                    selected.append(article)
    
    # 第二轮：按总分填充到 max
    all_sorted = sorted(articles, key=lambda x: -x.get("score", 0))
    for article in all_sorted:
        if len(selected) >= total_max:
            break
        if article not in selected:
            # 检查领域配额
            domain = article.get("domain", "general")
            domain_count = sum(1 for a in selected if a.get("domain") == domain)
            if domain_count < max_per_domain:
                selected.append(article)
    
    return selected

def generate_investment_analysis(article):
    """使用 GPT 生成投资视角分析"""
    api_key = OPENAI_KEY_FILE.read_text().strip() if OPENAI_KEY_FILE.exists() else None
    if not api_key:
        return "（投资分析待生成）"
    
    prompt = f"""你是一位专注于生命科学/生物技术领域的投资分析师。

请为以下论文/新闻生成简洁的投资视角分析（中文，100-150字）：

标题：{article.get('title', '')}
来源：{article.get('source', '')}
摘要：{article.get('summary', '')[:500]}

分析要点：
1. 这个发现/进展的突破性在哪里？
2. 潜在的商业化前景和市场规模
3. 相关的投资标的或公司（如有）
4. 主要风险和时间线

请直接输出分析，不要加标题或前缀。"""

    try:
        import urllib.request
        data = json.dumps({
            "model": "gpt-4o",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 300,
            "temperature": 0.7
        }).encode('utf-8')
        
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}"
            }
        )
        
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result['choices'][0]['message']['content'].strip()
    except Exception as e:
        print(f"  ⚠️ GPT analysis failed: {e}")
        return "（投资分析生成失败）"

def format_report(selected_articles, config):
    """格式化周报"""
    today = datetime.now()
    week_num = today.isocalendar()[1]
    
    lines = [
        f"🧬 生命科学前沿周报",
        f"{today.strftime('%Y-%m-%d')} | W{week_num:02d}",
        ""
    ]
    
    # 按领域分组
    by_domain = {}
    for article in selected_articles:
        domain = article.get("domain", "general")
        if domain not in by_domain:
            by_domain[domain] = []
        by_domain[domain].append(article)
    
    domains_order = ["aging", "bci", "medical", "biotech"]
    domain_names = {
        "aging": "🧓 抗衰老/长寿",
        "bci": "🧠 脑机接口",
        "medical": "💊 医学突破",
        "biotech": "🔬 生物技术前沿"
    }
    
    article_num = 1
    for domain in domains_order:
        if domain not in by_domain or not by_domain[domain]:
            continue
        
        lines.append("━" * 25)
        lines.append(domain_names.get(domain, domain))
        lines.append("━" * 25)
        
        for article in by_domain[domain]:
            title = article.get("title", "")[:80]
            source = article.get("source", "")
            link = article.get("link", "")
            
            # 强信号标记
            signal_mark = "⚡" if article.get("is_strong_signal") else ""
            researcher_mark = f"👤 {article.get('key_researcher')}" if article.get("has_key_researcher") else ""
            
            lines.append(f"\n{article_num}. [{source}] {title} {signal_mark}")
            if researcher_mark:
                lines.append(f"   {researcher_mark}")
            
            # 投资分析（简版，完整版在 PDF）
            summary = article.get("summary", "")[:200]
            lines.append(f"   → {summary}...")
            lines.append(f"   🔗 {link}")
            
            article_num += 1
        
        lines.append("")
    
    # 汇总
    lines.append("━" * 25)
    lines.append(f"📊 本周共收录 {len(selected_articles)} 篇重要进展")
    
    # 强信号汇总
    strong_count = sum(1 for a in selected_articles if a.get("is_strong_signal"))
    if strong_count > 0:
        lines.append(f"⚡ 其中 {strong_count} 篇为强信号（重大突破）")
    
    return "\n".join(lines)

def generate_pdf(selected_articles, config):
    """生成 PDF 版周报（含完整投资分析）"""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    
    today = datetime.now()
    week_num = today.isocalendar()[1]
    pdf_file = REPORTS_DIR / f"life-science-weekly-{today.strftime('%Y-%m-%d')}.pdf"
    
    # 注册中文字体
    font_path = "/System/Library/Fonts/PingFang.ttc"
    try:
        pdfmetrics.registerFont(TTFont('PingFang', font_path, subfontIndex=0))
        chinese_font = 'PingFang'
    except:
        chinese_font = 'Helvetica'
    
    doc = SimpleDocTemplate(str(pdf_file), pagesize=A4,
                           leftMargin=20*mm, rightMargin=20*mm,
                           topMargin=20*mm, bottomMargin=20*mm)
    
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='CNTitle', fontName=chinese_font, fontSize=18, leading=24, spaceAfter=12))
    styles.add(ParagraphStyle(name='CNHeading', fontName=chinese_font, fontSize=14, leading=18, spaceAfter=8, textColor=colors.darkblue))
    styles.add(ParagraphStyle(name='CNBody', fontName=chinese_font, fontSize=10, leading=14, spaceAfter=6))
    styles.add(ParagraphStyle(name='CNSmall', fontName=chinese_font, fontSize=9, leading=12, textColor=colors.grey))
    
    story = []
    
    # 标题
    story.append(Paragraph(f"🧬 生命科学前沿周报", styles['CNTitle']))
    story.append(Paragraph(f"{today.strftime('%Y-%m-%d')} | 第 {week_num} 周", styles['CNSmall']))
    story.append(Spacer(1, 10*mm))
    
    # 按领域分组
    domain_names = {
        "aging": "🧓 抗衰老/长寿",
        "bci": "🧠 脑机接口",
        "medical": "💊 医学突破",
        "biotech": "🔬 生物技术前沿"
    }
    
    by_domain = {}
    for article in selected_articles:
        domain = article.get("domain", "general")
        if domain not in by_domain:
            by_domain[domain] = []
        by_domain[domain].append(article)
    
    article_num = 1
    for domain in ["aging", "bci", "medical", "biotech"]:
        if domain not in by_domain:
            continue
        
        story.append(Paragraph(domain_names.get(domain, domain), styles['CNHeading']))
        story.append(Spacer(1, 3*mm))
        
        for article in by_domain[domain]:
            # 标题
            title = article.get('title', '')[:100]
            source = article.get('source', '')
            story.append(Paragraph(f"<b>{article_num}. [{source}]</b> {title}", styles['CNBody']))
            
            # 作者（如有大牛）
            if article.get('has_key_researcher'):
                story.append(Paragraph(f"👤 关键作者: {article.get('key_researcher')}", styles['CNSmall']))
            
            # 摘要
            summary = article.get('summary', '')[:300]
            story.append(Paragraph(f"📖 {summary}...", styles['CNBody']))
            
            # 投资分析（生成或占位）
            analysis = article.get('investment_analysis', '')
            if not analysis:
                analysis = generate_investment_analysis(article)
                article['investment_analysis'] = analysis
            story.append(Paragraph(f"💰 投资视角: {analysis}", styles['CNBody']))
            
            # 链接
            link = article.get('link', '')
            story.append(Paragraph(f"🔗 {link}", styles['CNSmall']))
            story.append(Spacer(1, 5*mm))
            
            article_num += 1
        
        story.append(Spacer(1, 5*mm))
    
    doc.build(story)
    return pdf_file

def save_report(report_text, selected_articles, config):
    """保存周报（文本 + JSON + PDF）"""
    today = datetime.now()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    
    # 保存文本版
    report_file = REPORTS_DIR / f"weekly-{today.strftime('%Y-%m-%d')}.md"
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write(report_text)
    
    # 保存详细 JSON
    json_file = REPORTS_DIR / f"weekly-{today.strftime('%Y-%m-%d')}.json"
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump({
            "date": today.strftime("%Y-%m-%d"),
            "week": today.isocalendar()[1],
            "articles": selected_articles,
            "generated_at": datetime.now().isoformat()
        }, f, ensure_ascii=False, indent=2)
    
    # 生成 PDF
    pdf_file = None
    try:
        print("  📄 生成 PDF...")
        pdf_file = generate_pdf(selected_articles, config)
        print(f"  ✓ PDF: {pdf_file}")
        
        # 同步到 Google Drive
        gdrive_dest = "gdrive:Pepper/生命科学周报/"
        subprocess.run(
            ["rclone", "copy", str(pdf_file), gdrive_dest],
            capture_output=True, timeout=60
        )
        print(f"  ✓ 已同步到 Google Drive")
    except Exception as e:
        print(f"  ⚠️ PDF 生成失败: {e}")
    
    return report_file, json_file, pdf_file

def send_telegram(message):
    """发送 Telegram"""
    try:
        # 分段发送（Telegram 限制 4096 字符）
        max_len = 4000
        parts = []
        current = ""
        
        for line in message.split("\n"):
            if len(current) + len(line) + 1 > max_len:
                parts.append(current)
                current = line
            else:
                current += "\n" + line if current else line
        if current:
            parts.append(current)
        
        for i, part in enumerate(parts):
            if i > 0:
                part = f"(续 {i+1}/{len(parts)})\n\n" + part
            
            subprocess.run(
                ["openclaw", "message", "send",
                 "--channel", "telegram",
                 "--target", "8548089012",
                 "--message", part],
                capture_output=True,
                timeout=30
            )
        return True
    except Exception as e:
        print(f"Telegram failed: {e}")
        return False

def main():
    dry_run = "--dry-run" in sys.argv
    do_send = "--send" in sys.argv
    
    print(f"🧬 生命科学前沿周报生成 - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 50)
    
    # 加载配置
    config = load_config()
    
    # 获取本周文章
    print("\n📥 加载本周索引...")
    articles = get_week_articles()
    print(f"  共 {len(articles)} 篇文章")
    
    if not articles:
        print("⚠️ 本周无文章，请先运行 daily-scan.py")
        return 1
    
    # 筛选 Top 文章
    print("\n🎯 筛选 Top 文章...")
    selected = select_top_articles(articles, config)
    print(f"  选中 {len(selected)} 篇")
    
    # 生成周报
    print("\n📝 生成周报...")
    report = format_report(selected, config)
    
    # 保存
    report_file, json_file, pdf_file = save_report(report, selected, config)
    print(f"\n✅ 周报已保存:")
    print(f"  - {report_file}")
    print(f"  - {json_file}")
    if pdf_file:
        print(f"  - {pdf_file} (已同步 Google Drive)")
    
    # 预览
    print("\n" + "=" * 50)
    print("📋 周报预览:")
    print("=" * 50)
    print(report[:2000] + "..." if len(report) > 2000 else report)
    
    # 发送
    if do_send and not dry_run:
        print("\n📤 发送 Telegram...")
        if send_telegram(report):
            print("✅ 发送成功")
        else:
            print("❌ 发送失败")
    elif dry_run:
        print("\n[dry-run] 跳过发送")
    else:
        print("\n💡 使用 --send 参数发送 Telegram")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
