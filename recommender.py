#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
推荐输出模块 — 格式化输出高潜力股票推荐。
"""

MARKET_NAMES = {0: 'SZ', 1: 'SH'}


def format_recommendations(scored_stocks, top_n=5, criteria_desc=''):
    """
    格式化输出推荐结果。
    返回 (formatted_text, top_list) 分别是展示文本和 topN 数据。
    """
    top = scored_stocks[:top_n]
    lines = []
    lines.append('')
    lines.append('=' * 88)
    lines.append('  量化分析推荐结果')
    if criteria_desc:
        lines.append(f'  筛选条件: {criteria_desc}')
    lines.append(f'  共分析 {len(scored_stocks)} 只候选股，以下为潜力得分前 {top_n} 名:')
    lines.append('=' * 88)

    if not top:
        lines.append('')
        lines.append('  (无符合条件的股票)')
        return '\n'.join(lines), []

    # 表头
    header_row = (
        f"  {'排名':<4} {'代码':<8} {'名称':<10} {'现价':<8} {'所属行业':<12} "
        f"{'价值':<6} {'动量':<6} {'质量':<6} {'技术':<6} {'板块':<6} {'总分':<6}"
    )
    lines.append(header_row)
    lines.append('  ' + '-' * 86)

    top_list = []
    for rank, s in enumerate(top, 1):
        code = s['code']
        mkt = MARKET_NAMES.get(s.get('market', 0), '??')
        name = s['name']
        price = s['price']
        industry = s.get('industry', '-')[:12]
        sv = s.get('score_value', 0)
        sm = s.get('score_momentum', 0)
        sq = s.get('score_quality', 0)
        st = s.get('score_technical', 0)
        ss = s.get('score_sector', 0)
        fs = s.get('final_score', 0)

        row = (
            f"  #{rank:<3} {code:<8} {name:<10} {price:<8.2f} {industry:<12} "
            f"{sv:<6.1f} {sm:<6.1f} {sq:<6.1f} {st:<6.1f} {ss:<6.1f} {fs:<6.1f}"
        )
        lines.append(row)
        top_list.append(s)

    lines.append('  ' + '-' * 86)
    lines.append('')
    lines.append('  推荐理由详析:')
    lines.append('  ' + '-' * 86)

    for rank, s in enumerate(top, 1):
        lines.append(f'')
        lines.append(f'  [#{rank}] {s["code"]} {s["name"]}  |  当前价格: {s["price"]:.2f} 元  |  得分: {s["final_score"]:.1f}')
        lines.append(f'        行业: {s.get("industry", "未知")}')
        reasons = _build_reasons(s)
        for r in reasons:
            lines.append(f'        • {r}')

    lines.append('')
    lines.append('=' * 88)
    return '\n'.join(lines), top_list


def _build_reasons(s):
    """根据各因子得分生成推荐理由"""
    reasons = []

    score_names = [
        ('score_value', '价值因子', 70),
        ('score_momentum', '动量因子', 70),
        ('score_quality', '质量因子', 70),
        ('score_technical', '技术因子', 65),
        ('score_sector', '板块因子', 65),
    ]

    for key, label, threshold in score_names:
        sc = s.get(key, 0)
        if sc >= threshold:
            reasons.append(f'{label}得分较高 ({sc:.0f}/100)')
        elif sc <= 30:
            reasons.append(f'{label}得分偏低 ({sc:.0f}/100)，需关注风险')

    # 具体数据点
    pe = s.get('pe_dynamic', 0)
    pb = s.get('pb', 0)
    if 0 < pe < 30:
        reasons.append(f'动态PE={pe:.1f}，估值合理')
    elif pe >= 30:
        reasons.append(f'动态PE={pe:.1f}，估值偏高')
    elif pe < 0:
        reasons.append('当前亏损 (PE为负)')

    if 0 < pb < 3:
        reasons.append(f'市净率PB={pb:.2f}，资产估值较低')

    roe = s.get('roe', 0)
    if roe > 15:
        reasons.append(f'ROE={roe:.1f}%，盈利能力优秀')
    elif roe > 10:
        reasons.append(f'ROE={roe:.1f}%，盈利能力良好')

    chg_60 = s.get('change_60d', 0)
    if chg_60 > 20:
        reasons.append(f'60日涨幅{chg_60:.1f}%，中期趋势强劲')
    elif chg_60 < -10:
        reasons.append(f'60日跌幅{chg_60:.1f}%，处于超跌状态')

    vol_ratio = s.get('volume_ratio', 0)
    if vol_ratio > 1.5:
        reasons.append(f'量比{vol_ratio:.2f}，近期成交活跃')

    return reasons[:6]


def format_summary(scored_stocks, top_n=5):
    """输出简要摘要"""
    top = scored_stocks[:top_n]
    if not top:
        return '无符合条件的股票。'

    lines = []
    for rank, s in enumerate(top, 1):
        lines.append(
            f'  {rank}. {s["code"]} {s["name"]:<8} '
            f'¥{s["price"]:<8.2f} '
            f'得分:{s["final_score"]:.1f}  '
            f'行业:{s.get("industry", "-")[:10]}'
        )
    return '\n'.join(lines)
