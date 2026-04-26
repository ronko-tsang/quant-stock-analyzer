#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据获取模块 — 基于新浪财经 + 东方财富数据中心 + push2his K线。
复用原 mx_stock_simulator.py 中 make_request 的请求 + 异常捕获模式。
负责：全市场行情、板块映射、K线数据 的实时拉取。
"""

import re
import time
import json
import requests

# ————————— API 地址 —————————
SINA_LIST_URL = 'http://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData'
EM_KLINES_URL = 'https://push2his.eastmoney.com/api/qt/stock/kline/get'
EM_DATACENTER_URL = 'https://datacenter.eastmoney.com/api/data/v1/get'

EASTMONEY_TOKEN = os.getenv('EASTMONEY_TOKEN', 'bd1d9ddb04089700cf9c27f6f7426281')

HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
        'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    ),
}

_session = None


def _get_session():
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update(HEADERS)
    return _session


def _make_request(url, params, timeout=15, max_retries=3, referer=None):
    """
    HTTP GET — 延续原 mx_stock_simulator 的 make_request 稳健模式：
    重试 + 异常捕获 → 返回 dict 或 None。
    """
    sess = _get_session()
    headers = dict(HEADERS)
    if referer:
        headers['Referer'] = referer

    for attempt in range(max_retries):
        try:
            r = sess.get(url, params=params, headers=headers, timeout=timeout)
            r.raise_for_status()
            text = r.text.strip()
            if not text:
                continue

            # 东方财富 JSONP 剥离
            if text[0] != '[' and text[0] != '{':
                m = re.search(r'\(\s*(\[.*\]|\{.*\})\s*\)', text, re.DOTALL)
                if m:
                    text = m.group(1)
                else:
                    continue

            return json.loads(text) if text[0] in ('[', '{') else None
        except (requests.RequestException, ValueError, json.JSONDecodeError):
            if attempt < max_retries - 1:
                time.sleep(0.6 * (attempt + 1))
    return None


# ———————————————————— 核心数据接口 ————————————————————

def fetch_all_stocks():
    """
    新浪财经获取全市场 A 股实时行情（PE / PB / 价格 / 市值 / 换手率）。
    自动分页，页间延时防限流。
    返回 list[dict]
    """
    all_stocks = []
    page = 1
    page_size = 100
    max_pages = 60

    while page <= max_pages:
        params = {
            'page': page,
            'num': page_size,
            'sort': 'symbol',
            'asc': 1,
            'node': 'hs_a',
            'symbol': '',
            '_s_r_a': 'page',
        }
        data = _make_request(
            SINA_LIST_URL, params, timeout=20,
            referer='https://finance.sina.com.cn/'
        )
        if not data or not isinstance(data, list) or len(data) == 0:
            break

        for item in data:
            try:
                all_stocks.append(_normalize_sina_stock(item))
            except (ValueError, KeyError):
                continue

        if len(data) < page_size:
            break
        page += 1
        time.sleep(0.35)

    return all_stocks


def fetch_sector_mapping():
    """
    东方财富数据中心获取 A 股代码 → 行业/板块 的映射。
    返回 dict: {股票代码: 行业名称}
    """
    mapping = {}
    page = 1
    page_size = 500
    max_pages = 15

    while page <= max_pages:
        params = {
            'sortColumns': 'SECURITY_CODE',
            'sortTypes': '1',
            'pageSize': page_size,
            'pageNumber': page,
            'reportName': 'RPT_LICO_FN_CPD',
            'columns': 'SECURITY_CODE,SECURITY_NAME_ABBR,BOARD_NAME,WEIGHTAVG_ROE',
            'filter': '(ISNEW="1")(SECURITY_TYPE_CODE="058001001")',
            'source': 'WEB',
            'client': 'WEB',
        }
        data = _make_request(
            EM_DATACENTER_URL, params, timeout=20,
            referer='https://data.eastmoney.com/'
        )
        if not data or not data.get('success'):
            break

        result = data.get('result', {})
        rows = result.get('data') or []
        for row in rows:
            code = row.get('SECURITY_CODE', '')
            name = row.get('SECURITY_NAME_ABBR', '')
            board = row.get('BOARD_NAME', '')
            roe = row.get('WEIGHTAVG_ROE')
            if code:
                mapping[code] = {
                    'industry': board,
                    'roe': _safe_float(roe),
                }

        pages = result.get('pages', 0)
        if page >= pages:
            break
        page += 1
        time.sleep(0.4)

    return mapping


def fetch_klines(stock_code, market, days=30):
    """
    push2his 拉取单只股票日K线（前复权）。
    market: 0=深交所, 1=上交所
    返回 list[dict] 含 date, open, close, high, low, volume, turnover
    """
    secid = f'{market}.{stock_code}'
    params = {
        'secid': secid,
        'fields1': 'f1,f2,f3,f4,f5,f6',
        'fields2': 'f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61',
        'klt': 101,
        'fqt': 1,
        'end': '20500101',
        'lmt': min(days + 10, 90),
        'ut': EASTMONEY_TOKEN,
    }
    data = _make_request(
        EM_KLINES_URL, params, timeout=15,
        referer='https://quote.eastmoney.com/'
    )
    if not data or data.get('rc') != 0:
        return []

    raw = (data.get('data') or {}).get('klines') or []
    bars = []
    for line in raw:
        parts = line.split(',')
        if len(parts) < 11:
            continue
        bars.append({
            'date':          parts[0],
            'open':          float(parts[1]),
            'close':         float(parts[2]),
            'high':          float(parts[3]),
            'low':           float(parts[4]),
            'volume':        int(parts[5]),
            'turnover':      float(parts[6]),
            'amplitude':     float(parts[7]),
            'change_pct':    float(parts[8]),
            'change':        float(parts[9]),
            'turnover_rate': float(parts[10]),
        })
    return bars


def fetch_sector_performance():
    """
    通过 Sina 接口获取主要行业板块近 5 日涨跌。
    若 API 不可用则返回空列表 — 主程序会自动计算替代值。
    """
    url = 'http://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData'
    params = {
        'page': 1, 'num': 200, 'sort': 'changepercent', 'asc': 0,
        'node': 'sw_bk',
        '_s_r_a': 'page',
    }
    data = _make_request(url, params, timeout=15, referer='https://finance.sina.com.cn/')
    if not data or not isinstance(data, list):
        return []

    sectors = []
    for item in data:
        try:
            sectors.append({
                'name':       item.get('name', ''),
                'code':       item.get('code', ''),
                'change_pct': _safe_float(item.get('changepercent')),
                'price':      _safe_float(item.get('trade')),
            })
        except (ValueError, KeyError):
            continue
    return sectors


def compute_sector_performance(stocks):
    """
    从全市场股票数据自算板块表现：按行业聚合当日平均涨跌幅。
    返回 list[dict] → 与 fetch_sector_performance() 格式一致
    """
    from collections import defaultdict
    groups = defaultdict(list)

    for s in stocks:
        ind = s.get('industry', '')
        if ind:
            groups[ind].append(s['change_pct'])

    result = []
    for name, changes in groups.items():
        if len(changes) >= 3:
            avg = sum(changes) / len(changes)
            result.append({
                'name': name,
                'code': '',
                'change_pct': round(avg, 2),
                'price': 0.0,
            })
    result.sort(key=lambda x: x['change_pct'], reverse=True)
    return result


# ———————————————————— 工具函数 ————————————————————

def _safe_float(val):
    if val is None or val == '-' or val == '':
        return 0.0
    try:
        return float(val)
    except (ValueError, TypeError):
        return 0.0


def _normalize_sina_stock(item):
    """新浪股票数据 → 标准 dict"""
    code = item.get('code', '')
    # 判断市场: 6xxxxx=上海(1), 0xxxxx/3xxxxx/2xxxxx/9xxxxx=深圳(0)
    if code.startswith('6'):
        market = 1
    else:
        market = 0

    return {
        'code':          code,
        'name':          item.get('name', ''),
        'market':        market,
        'price':         _safe_float(item.get('trade')),
        'change_pct':    _safe_float(item.get('changepercent')),
        'volume':        int(_safe_float(item.get('volume'))),
        'turnover':      _safe_float(item.get('amount')),
        'open':          _safe_float(item.get('open')),
        'high':          _safe_float(item.get('high')),
        'low':           _safe_float(item.get('low')),
        'prev_close':    _safe_float(item.get('settlement')),
        'turnover_rate': _safe_float(item.get('turnoverratio')),
        'pe_dynamic':    _safe_float(item.get('per')),
        'pb':            _safe_float(item.get('pb')),
        'total_cap':     _safe_float(item.get('mktcap')),
        'float_cap':     _safe_float(item.get('nmc')),
        # 以下字段需从其他数据源补充
        'amplitude':     0.0,
        'volume_ratio':  1.0,
        'change_60d':    0.0,
        'roe':           0.0,
        'industry':      '',
        'pe_static':     _safe_float(item.get('per')),
    }


def enrich_stocks_with_sectors(stocks, sector_map):
    """
    将行业映射数据合并到股票列表中。
    sector_map: {code: {'industry': ..., 'roe': ...}}
    """
    for s in stocks:
        code = s['code']
        if code in sector_map:
            info = sector_map[code]
            s['industry'] = info.get('industry', '')
            s['roe'] = info.get('roe', 0.0)
    return stocks
