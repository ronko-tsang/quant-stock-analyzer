#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
筛选过滤模块 — 按价格区间和/或板块筛选候选股票。
"""

from sector_mapping import filter_by_sectors


def screen_stocks(all_stocks, min_price=None, max_price=None, sectors=None):
    """
    综合筛选入口。
    参数:
        all_stocks: 全市场股票列表 (list[dict])
        min_price:  最低价格（含），None 表示不限
        max_price:  最高价格（含），None 表示不限
        sectors:    板块列表，None 或 [] 表示不限
    返回:
        筛选后的股票列表 (list[dict])
    """
    candidates = all_stocks

    # 1. 价格区间过滤
    if min_price is not None or max_price is not None:
        candidates = _filter_by_price(candidates, min_price, max_price)

    # 2. 板块过滤
    if sectors:
        candidates = filter_by_sectors(candidates, sectors)

    return candidates


def _filter_by_price(stocks, min_price, max_price):
    """按价格区间过滤，排除无效价格（0 或负值视为数据缺失，保留）"""
    result = []
    for s in stocks:
        price = s.get('price', 0.0)
        if price <= 0:
            continue
        if min_price is not None and price < min_price:
            continue
        if max_price is not None and price > max_price:
            continue
        result.append(s)
    return result
