# 🧬 生命科学前沿周报

自动化扫描全球顶级生命科学期刊，每周六推送前沿进展简报。

## 关注领域

- 🧓 抗衰老/长寿
- 🧠 脑机接口
- 💊 医学突破
- 🔬 生物技术前沿

## 数据源

### Tier S (权重 x5) — 顶级期刊主刊
- Nature, Science, Cell

### Tier A (权重 x4) — 顶级子刊
- Nature Medicine, Nature Biotechnology, Nature Aging, Nature Neuroscience
- NEJM, Lancet, Science Translational Medicine

### Tier B (权重 x3) — Cell/Science 子刊
- Cell Stem Cell, Neuron, Cell Metabolism, Science Advances

### Tier C (权重 x2) — 专业期刊
- PNAS, eLife, Aging Cell, GeroScience, Journal of Neural Engineering

### Tier D (权重 x1) — 预印本
- bioRxiv, medRxiv

### 产业动态
- STAT News, Endpoints News, FDA Press, FierceBiotech

## 筛选机制

### 强信号自动入选
- 顶刊封面/亮点
- FDA/EMA 批准
- First-in-human 试验
- Phase III 阳性结果

### 关键词权重
- 高权重：breakthrough, cure, first-in-human, FDA approved...
- 领域关键词：longevity, BCI, CRISPR therapy...

### 大牛追踪
- 抗衰老：David Sinclair, Shinya Yamanaka...
- 脑机：Krishna Shenoy, Edward Chang...
- 基因治疗：Jennifer Doudna, Feng Zhang, David Liu...

## 自动化流程

```
Mon-Sat 08:00: daily-scan.py   # 每日扫描
Friday  22:00: weekly-digest.py # 周报生成  
Saturday 08:00: 发送 Telegram   # 周报推送
```

## 使用方法

```bash
# 每日扫描
python3 scripts/daily-scan.py

# 扫描 + 强信号告警
python3 scripts/daily-scan.py --alert

# 生成周报（预览）
python3 scripts/weekly-digest.py --dry-run

# 生成周报并发送
python3 scripts/weekly-digest.py --send
```

## 输出格式

每条论文包含：
- 标题 + 来源
- 作者介绍（如为大牛）
- 主要发现
- 投资视角分析
- 原文链接

---

Created: 2026-02-06
Maintained by: Pepper 🌶️
