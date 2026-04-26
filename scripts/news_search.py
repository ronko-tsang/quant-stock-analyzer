#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
东方财富妙想资讯搜索模块
基于东方财富妙想金融大模型搜索能力，获取新闻、公告、研报、政策等时效性信息。
API Key: https://marketing.dfcfs.com/views/finskillshub/indexuNdYscEA?appfenxiang=1
"""

import os
import requests

EASTMONEY_APIKEY = os.getenv('EASTMONEY_APIKEY')
NEWS_SEARCH_URL = 'https://mkapi2.dfcfs.com/finskillshub/api/claw/news-search'


def search_eastmoney_news(query, top_k=5, api_key=None):
    """
    调用东方财富妙想资讯搜索API。

    参数:
        query:   搜索query（可以是股票名称、代码、板块名称或任意金融问题）
        top_k:   返回条数上限（默认5）
        api_key: API Key，默认从环境变量 EASTMONEY_APIKEY 读取

    返回:
        list[dict]，每条含 title, secuList, trunk
        空列表表示请求失败或无结果
    """
    key = api_key or EASTMONEY_APIKEY
    if not key:
        raise ValueError(
            '请先设置 EASTMONEY_APIKEY 环境变量:\n'
            '  export EASTMONEY_APIKEY="你的apikey"\n'
            '获取地址: https://marketing.dfcfs.com/views/finskillshub/indexuNdYscEA?appfenxiang=1'
        )

    headers = {
        'Content-Type': 'application/json',
        'apikey': key,
    }
    data = {'query': query}

    try:
        resp = requests.post(
            NEWS_SEARCH_URL,
            headers=headers,
            json=data,
            timeout=20,
        )
        resp.raise_for_status()
        result = resp.json()

        items = []
        if isinstance(result, dict):
            items = result.get('data', {}).get('list', [])
        elif isinstance(result, list):
            items = result

        return items[:top_k]

    except requests.exceptions.RequestException as e:
        print(f'[news_search] 请求失败: {e}')
        return []
    except (ValueError, KeyError) as e:
        print(f'[news_search] 解析失败: {e}')
        return []


def batch_search_stock_news(stocks, top_k=3, api_key=None):
    """
    批量为股票列表查询近期资讯。

    参数:
        stocks:  list[dict]，每项需含 code 和 name 字段
        top_k:   每只股票返回的资讯条数
        api_key: API Key

    返回:
        dict {股票代码: [资讯列表]}，直接附加到原 stocks 列表每一项的 _news 字段
    """
    key = api_key or EASTMONEY_APIKEY
    if not key:
        print('[news_search] 警告: 未设置 EASTMONEY_APIKEY，跳过资讯查询')
        return {}

    results = {}
    for stock in stocks:
        code = stock.get('code', '')
        name = stock.get('name', '')
        if not name:
            continue

        query = f'{name} {code}' if code else name
        news = search_eastmoney_news(query, top_k=top_k, api_key=key)
        results[code] = news
        stock['_news'] = news

    return results


def format_news_summary(news_list):
    """
    将资讯列表格式化为可读文本。
    参数:
        news_list: search_eastmoney_news 返回的列表
    返回:
        str
    """
    if not news_list:
        return '  暂无相关资讯'

    lines = []
    for i, item in enumerate(news_list, 1):
        title = item.get('title', '无标题')
        trunk = item.get('trunk', '')
        secu = item.get('secuList', [])
        tags = [s.get('secuName', '') for s in secu if s.get('secuName')]
        tag_str = f" 涉及: {', '.join(tags)}" if tags else ''
        lines.append(f'  [{i}] {title}{tag_str}')
        if trunk:
            lines.append(f'      {trunk[:100]}...' if len(trunk) > 100 else f'      {trunk}')
    return '\n'.join(lines)


if __name__ == '__main__':
    import sys

    if len(sys.argv) < 2:
        print('使用方式: python news_search.py <搜索内容>')
        print('示例: python news_search.py 贵州茅台')
        sys.exit(1)

    query = ' '.join(sys.argv[1:])
    print(f'搜索: {query}')
    print('-' * 60)

    news = search_eastmoney_news(query, top_k=5)
    if not news:
        print('未找到相关资讯')
    else:
        print(format_news_summary(news))
