#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量化股票分析系统 - 主程序入口
功能：按价格区间 / 板块 / 组合条件 筛选全市场股票，
      基于多因子模型打分，输出高潜力推荐。
"""

import sys
import time

from data_fetcher     import (fetch_all_stocks, fetch_sector_mapping,
                                 enrich_stocks_with_sectors, fetch_sector_performance,
                                 compute_sector_performance)
from screener         import screen_stocks
from strategy_analyzer import analyze
from recommender      import format_recommendations, format_summary
from sector_mapping   import AVAILABLE_SECTORS


def main():
    print()
    print('╔══════════════════════════════════════════════════╗')
    print('║        A 股量化分析系统 — 智能选股推荐          ║')
    print('║       基于东方财富实时数据 + 多因子模型         ║')
    print('╚══════════════════════════════════════════════════╝')
    print()

    # ——— 交互式输入 ———
    mode = _choose_mode()
    min_price, max_price, sectors = None, None, None

    if mode == 1:
        min_price, max_price = _input_price_range()
    elif mode == 2:
        sectors = _input_sectors()
    else:
        min_price, max_price = _input_price_range()
        print()
        sectors = _input_sectors()

    # 构建筛选条件描述
    conditions = []
    if min_price is not None or max_price is not None:
        lo = f'{min_price:.1f}' if min_price is not None else '不限'
        hi = f'{max_price:.1f}' if max_price is not None else '不限'
        conditions.append(f'价格: {lo}~{hi} 元')
    if sectors:
        conditions.append('板块: ' + '、'.join(sectors))
    criteria_desc = '，'.join(conditions) if conditions else '无限制'

    # ——— 数据获取 ———
    print()
    print('  [1/5] 正在从新浪财经拉取全市场实时行情...', end='', flush=True)
    all_stocks = fetch_all_stocks()
    if not all_stocks:
        print('\n  ❌ 获取行情数据失败，请检查网络后重试。')
        sys.exit(1)
    print(f' 获取到 {len(all_stocks)} 只股票')

    # ——— 行业映射 ———
    print('  [2/5] 正在拉取行业分类与ROE数据...', end='', flush=True)
    sector_map = fetch_sector_mapping()
    all_stocks = enrich_stocks_with_sectors(all_stocks, sector_map)
    print(f' {len(sector_map)} 条行业映射')

    # ——— 板块表现 ———
    print('  [3/5] 正在计算板块涨跌排名...', end='', flush=True)
    sector_data = fetch_sector_performance()
    if not sector_data:
        sector_data = compute_sector_performance(all_stocks)
    print(f' {len(sector_data)} 个板块')

    # ——— 筛选 ———
    print('  [4/5] 按条件筛选候选股...', end='', flush=True)
    candidates = screen_stocks(all_stocks, min_price, max_price, sectors)
    print(f' 筛选出 {len(candidates)} 只候选股票')
    if not candidates:
        print()
        print('  ⚠ 未找到符合条件的股票，请放宽条件后重试。')
        _show_hint(min_price, max_price, sectors)
        sys.exit(0)

    # ——— 量化分析 ———
    print('  [5/5] 正在运行多因子量化分析...', end='', flush=True)
    scored = analyze(candidates, sector_data, use_kline=(len(candidates) <= 40))
    print(f' 完成')

    # ——— 输出 ———
    text, top_list = format_recommendations(scored, top_n=5, criteria_desc=criteria_desc)
    print(text)

    # ——— 可选：展示更多 ———
    if len(scored) > 5:
        print()
        try:
            more = input('  是否查看前10名？(y/N): ').strip().lower()
            if more == 'y':
                more_text, _ = format_recommendations(scored, top_n=10, criteria_desc=criteria_desc)
                print(more_text)
        except (EOFError, KeyboardInterrupt):
            pass

    print()
    print('  分析完成。数据基于东方财富实时行情，仅供参考，不构成投资建议。')
    print()


# ———————————————————— 交互输入 ————————————————————

def _choose_mode():
    print('  请选择筛选方式:')
    print()
    print('    [1] 仅按价格区间')
    print('    [2] 仅按板块')
    print('    [3] 价格区间 + 板块 (组合筛选)')
    print()

    while True:
        try:
            choice = input('  请输入选项 (1/2/3): ').strip()
            if choice in ('1', '2', '3'):
                return int(choice)
            print('  ⚠ 请输入 1、2 或 3')
        except (EOFError, KeyboardInterrupt):
            print('\n  已取消')
            sys.exit(0)


def _input_price_range():
    print()
    print('  请输入价格区间 (单位: 元)')
    print()

    while True:
        try:
            lo_str = input('  最低价格 (直接回车=不限): ').strip()
            if lo_str == '':
                min_p = None
            else:
                min_p = float(lo_str)
                if min_p < 0:
                    print('  ⚠ 价格不能为负数')
                    continue

            hi_str = input('  最高价格 (直接回车=不限): ').strip()
            if hi_str == '':
                max_p = None
            else:
                max_p = float(hi_str)
                if max_p < 0:
                    print('  ⚠ 价格不能为负数')
                    continue

            if min_p is not None and max_p is not None and min_p > max_p:
                print('  ⚠ 最低价不能大于最高价')
                continue

            return min_p, max_p
        except ValueError:
            print('  ⚠ 请输入有效数字')
        except (EOFError, KeyboardInterrupt):
            print('\n  已取消')
            sys.exit(0)


def _input_sectors():
    print()
    print('  可选板块:')
    _print_columns(AVAILABLE_SECTORS, cols=4)
    print()

    print('  输入板块名，多个板块用逗号分隔 (如: 新能源,半导体)')
    print('  直接回车 = 不限板块')
    print()

    while True:
        try:
            raw = input('  请输入板块: ').strip()
            if not raw:
                return None

            parts = [p.strip() for p in raw.replace('，', ',').split(',') if p.strip()]
            invalid = [p for p in parts if p not in AVAILABLE_SECTORS]
            if invalid:
                print(f'  ⚠ 未识别的板块: {", ".join(invalid)}')
                print(f'  可选板块: {", ".join(AVAILABLE_SECTORS)}')
                continue
            return parts if parts else None
        except (EOFError, KeyboardInterrupt):
            print('\n  已取消')
            sys.exit(0)


def _print_columns(items, cols=4):
    """列式打印板块列表"""
    max_w = max(len(it) for it in items) + 2
    for i in range(0, len(items), cols):
        row = items[i:i + cols]
        line = '    ' + ''.join(f'{r:<{max_w}}' for r in row)
        print(line)


def _show_hint(min_p, max_p, sectors):
    """无结果时给出建议"""
    print()
    print('  建议:')
    if sectors:
        print(f'    - 尝试扩大板块范围或去掉板块限制')
    if min_p is not None and max_p is not None:
        span = max_p - min_p
        if span < 10:
            print(f'    - 尝试扩大价格区间 (当前跨度仅 {span:.0f} 元)')
    print(f'    - 可尝试不设限制查看全市场分析')


# ———————————————————— 命令行快捷模式 ————————————————————

def quick_run(min_price=None, max_price=None, sectors=None, top_n=5):
    """供外部调用的快捷接口"""
    all_stocks = fetch_all_stocks()
    if not all_stocks:
        print('❌ 获取行情数据失败')
        return

    sector_map = fetch_sector_mapping()
    all_stocks = enrich_stocks_with_sectors(all_stocks, sector_map)
    sector_data = fetch_sector_performance()
    if not sector_data:
        sector_data = compute_sector_performance(all_stocks)
    candidates = screen_stocks(all_stocks, min_price, max_price, sectors)
    if not candidates:
        print('⚠ 未找到符合条件的股票')
        _show_hint(min_price, max_price, sectors)
        return

    scored = analyze(candidates, sector_data, use_kline=(len(candidates) <= 40))
    text, _ = format_recommendations(scored, top_n=top_n)
    print(text)


if __name__ == '__main__':
    main()
