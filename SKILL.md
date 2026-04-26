---
name: quant-stock-analyzer
description: "A股量化选股分析系统。基于多因子模型（价值、动量、质量、技术、板块）对全市场A股综合打分排序，筛选高潜力股票。支持价格区间、板块过滤，结合东方财富妙想资讯搜索获取新闻、公告、研报。适用于：选股、量化分析、股票筛选、A股投资研究。"
compatibility: "Requires Python 3.10+, internet access for fetching stock data, and EASTMONEY_APIKEY for news search."
metadata:
  author: quant-stock-analyzer
  version: "1.0"
---

# A股量化选股分析系统 (quant-stock-analyzer)

全市场A股量化筛选工具，融合多因子打分模型与东方财富妙想资讯搜索，为选股决策提供定量+定性双重支撑。

## 环境准备

```bash
# 设置东方财富妙想 API Key（用于资讯搜索，行情数据无需此Key）
export EASTMONEY_APIKEY='你的apikey'
# 获取地址: https://marketing.dfcfs.com/views/finskillshub/indexuNdYscEA?appfenxiang=1

# 安装依赖
pip install requests
```

## 快速参考

| 场景 | 操作 |
|------|------|
| 交互式筛选 | `python main.py` |
| 按价格区间选股 | `screen_stocks(all_stocks, min_price=5, max_price=50)` |
| 按板块选股 | `screen_stocks(all_stocks, sectors=['医药'])` |
| 多因子打分分析 | `analyze(candidates, sector_data)` |
| 搜索个股资讯 | `search_eastmoney_news('贵州茅台')` |
| 快捷调用 | `quick_run(min_price=10, max_price=80, top_n=5)` |

## 系统架构

```
data_fetcher.py          全市场行情数据（新浪财经 + 东方财富）
    ├── fetch_all_stocks()          全市场A股实时行情
    ├── fetch_sector_mapping()      东方财富行业/板块映射
    ├── fetch_klines()             东方财富push2his日K线（前复权）
    └── fetch_sector_performance()  行业板块涨跌

screener.py               初筛过滤（价格区间 + 板块）
strategy_analyzer.py       多因子量化打分
    ├── 价值因子 (25%)  PE、PB 越低越好
    ├── 动量因子 (25%)  60日涨跌幅、量比、当日涨跌幅
    ├── 质量因子 (20%)  ROE 越高越好
    ├── 技术因子 (15%)  换手率、振幅适中
    └── 板块因子 (15%)  所属板块当日涨幅排名

recommender.py            格式化输出推荐结果 + 推荐理由
scripts/news_search.py    东方财富妙想资讯搜索
```

## 核心接口

### 数据获取

```python
from data_fetcher import (
    fetch_all_stocks, fetch_sector_mapping, enrich_stocks_with_sectors,
    fetch_sector_performance, compute_sector_performance, fetch_klines,
)

all_stocks = fetch_all_stocks()                          # 全市场行情
sector_map = fetch_sector_mapping()                      # 行业映射
all_stocks = enrich_stocks_with_sectors(all_stocks, sector_map)
sector_data = fetch_sector_performance()                 # 板块涨跌
sector_data = compute_sector_performance(all_stocks)     # 或自算板块涨跌
bars = fetch_klines('600519', market=1, days=30)        # 日K线（前复权）
```

### 筛选与打分

```python
from screener import screen_stocks
from strategy_analyzer import analyze

candidates = screen_stocks(all_stocks, min_price=5, max_price=100, sectors=['医药'])
scored = analyze(candidates, sector_data, use_kline=(len(candidates) <= 40))
```

### 输出

```python
from recommender import format_recommendations

text, top_list = format_recommendations(scored, top_n=5)
print(text)
```

### 快捷调用

```python
from main import quick_run

quick_run(min_price=5, max_price=50, sectors=None, top_n=5)
```

## 完整工作流

```python
from data_fetcher import (
    fetch_all_stocks, fetch_sector_mapping, enrich_stocks_with_sectors,
    fetch_sector_performance, compute_sector_performance,
)
from screener import screen_stocks
from strategy_analyzer import analyze
from recommender import format_recommendations

all_stocks = fetch_all_stocks()
sector_map = fetch_sector_mapping()
all_stocks = enrich_stocks_with_sectors(all_stocks, sector_map)
sector_data = fetch_sector_performance() or compute_sector_performance(all_stocks)

candidates = screen_stocks(all_stocks, min_price=5, max_price=100, sectors=['医药'])
scored = analyze(candidates, sector_data, use_kline=True)
text, top_list = format_recommendations(scored, top_n=5)
print(text)
```

## 东方财富妙想资讯搜索

资讯搜索需设置 `EASTMONEY_APIKEY`（见上方环境准备）。

```bash
python scripts/news_search.py 贵州茅台
python scripts/news_search.py 半导体板块最新动态
```

```python
from scripts.news_search import search_eastmoney_news, format_news_summary, batch_search_stock_news

# 单次搜索
news = search_eastmoney_news('贵州茅台', top_k=5)
print(format_news_summary(news))

# 批量为候选股补充资讯
batch_search_stock_news(top_list, top_k=3)
for stock in top_list:
    print(f"\n{stock['name']} 最新资讯:")
    print(format_news_summary(stock.get('_news', [])))
```

### 返回字段

| 字段 | 释义 |
|------|------|
| `title` | 资讯标题 |
| `secuList` | 关联证券列表，含 code、name、type |
| `trunk` | 资讯正文或结构化数据 |

## 数据来源

| 数据类型 | 来源 |
|---------|------|
| 全市场行情 | 新浪财经 `vip.stock.finance.sina.com.cn` |
| K线数据 | 东方财富 `push2his.eastmoney.com` |
| 行业/板块 | 东方财富数据中心 `datacenter.eastmoney.com` |
| 资讯搜索 | 东方财富妙想 `mkapi2.dfcfs.com`（需 API Key） |

> 注意：行情数据来自新浪/东方财富公开 Web 接口，非交易所官方授权，仅供参考。

## 文件结构

```
quant-stock-analyzer/
├── SKILL.md                  技能说明
├── _meta.json                技能市场元数据
├── README.md                 项目简介
├── main.py                   主入口（交互式/快捷调用）
├── data_fetcher.py            行情数据获取
├── screener.py               初筛过滤
├── strategy_analyzer.py        多因子量化打分
├── recommender.py            结果输出
├── sector_mapping.py         板块映射
└── scripts/
    └── news_search.py        东方财富妙想资讯搜索
```
