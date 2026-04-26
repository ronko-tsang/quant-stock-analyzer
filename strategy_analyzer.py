#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
策略分析模块 — 多因子量化模型打分。
因子：
  1. 价值因子 (25%)  —— PE、PB 越低越好
  2. 动量因子 (25%)  —— 60日涨跌幅、量比、当日涨跌幅
  3. 质量因子 (20%)  —— ROE 越高越好
  4. 技术因子 (15%)  —— 换手率适中、振幅适中
  5. 板块因子 (15%)  —— 所属板块当日涨幅排名

所有因子使用百分位排名法 (percentile rank)，避免极值干扰。
"""

import math
from data_fetcher import fetch_klines


class FactorWeights:
    VALUE = 0.25
    MOMENTUM = 0.25
    QUALITY = 0.20
    TECHNICAL = 0.15
    SECTOR = 0.15


def analyze(stocks, sector_data=None, use_kline=True):
    """
    多因子综合分析入口。
    sector_data: fetch_sector_list() 返回的板块表现数据
    use_kline:   是否拉取 K 线做精细化技术分析（候选股较多时自动降级）
    返回按 final_score 降序排列的 list[dict]
    """
    if not stocks:
        return []

    n = len(stocks)

    # 构建板块涨跌映射，用于板块因子
    sector_map = _build_sector_map(sector_data)

    # ———— 1. 价值因子 ————
    pe_scores = _percentile_rank(
        [s['pe_dynamic'] for s in stocks],
        ascending=True,  # PE 越低越好
        invalid_threshold=0.1,  # 0 < PE < 0.1 视为无效
        invalid_score=40,
    )
    pb_scores = _percentile_rank(
        [s['pb'] for s in stocks],
        ascending=True,
        invalid_threshold=0.05,
        invalid_score=40,
    )
    value_scores = [0.6 * pe_scores[i] + 0.4 * pb_scores[i] for i in range(n)]

    # ———— 2. 动量因子 ————
    mom_60d = _percentile_rank(
        [s['change_60d'] for s in stocks],
        ascending=False,  # 涨幅越高越好（但极端值扣分由 percentile 天然处理）
    )
    mom_vol = _percentile_rank(
        [s['volume_ratio'] for s in stocks],
        ascending=False,  # 量比 >1 说明活跃
    )
    mom_today = _percentile_rank(
        [s['change_pct'] for s in stocks],
        ascending=False,
    )
    momentum_scores = [
        0.5 * mom_60d[i] + 0.3 * mom_vol[i] + 0.2 * mom_today[i]
        for i in range(n)
    ]

    # ———— 3. 质量因子 ————
    roe_vals = [s['roe'] for s in stocks]
    quality_scores = _percentile_rank(roe_vals, ascending=False)

    # ———— 4. 技术因子 ————
    # 换手率：太高（投机）或太低（无人气）都不好，取中等偏上
    turnover_vals = [s['turnover_rate'] for s in stocks]
    turnover_scores = _middle_rank(turnover_vals, ideal_pct=60)

    # 振幅：中等振幅较好
    amp_vals = [s['amplitude'] for s in stocks]
    amp_scores = _middle_rank(amp_vals, ideal_pct=55)

    tech_base = [0.6 * turnover_scores[i] + 0.4 * amp_scores[i] for i in range(n)]

    # ———— 5. 板块因子 ————
    sector_scores = []
    for s in stocks:
        sector_scores.append(_sector_score(s.get('industry', ''), sector_map))

    # ———— 综合加权 ————
    w = FactorWeights
    results = []
    for i, s in enumerate(stocks):
        final = (
            w.VALUE    * value_scores[i]
            + w.MOMENTUM * momentum_scores[i]
            + w.QUALITY  * quality_scores[i]
            + w.TECHNICAL * tech_base[i]
            + w.SECTOR   * sector_scores[i]
        )

        # 加惩罚项：PE 为负持续亏损
        pe = s.get('pe_dynamic', 0)
        penalty = 0
        if pe < 0:
            penalty = 10
        elif 0 <= pe < 5:
            # PE 极端低可能有问题（非经常损益）
            penalty = 3

        results.append({
            **s,
            'score_value':    round(value_scores[i], 1),
            'score_momentum': round(momentum_scores[i], 1),
            'score_quality':  round(quality_scores[i], 1),
            'score_technical': round(tech_base[i], 1),
            'score_sector':   round(sector_scores[i], 1),
            'final_score':    round(final - penalty, 1),
        })

    # 若候选股数量可控，用 K 线增强技术因子
    if use_kline and 3 <= n <= 40:
        results = _enhance_technical_with_klines(results)

    results.sort(key=lambda x: x['final_score'], reverse=True)
    return results


# ———————————————————— 子因子计算 ————————————————————

def _percentile_rank(values, ascending=True, invalid_threshold=None, invalid_score=40):
    """
    百分位排名打分。
    ascending=True  → 值越小分越高（如 PE）
    ascending=False → 值越大分越高（如 ROE）
    invalid_threshold: 低于此值视为数据缺失，给固定 invalid_score
    """
    n = len(values)
    if n == 0:
        return []

    # 找出有效值的索引
    valid_indices = []
    for i, v in enumerate(values):
        if invalid_threshold is not None and (v is None or abs(v) < invalid_threshold):
            continue
        valid_indices.append(i)

    if not valid_indices:
        return [50.0] * n

    valid_vals = [values[i] for i in valid_indices]
    sorted_pairs = sorted(enumerate(valid_vals), key=lambda x: x[1])
    rank_map = {}
    m = len(sorted_pairs)
    for rank_pos, (orig_idx, _) in enumerate(sorted_pairs):
        percentile = (rank_pos / (m - 1)) * 100 if m > 1 else 50
        if ascending:
            # 值越小越好 → 最小值的 percentile=0 应得最高分100
            percentile = 100 - percentile
        rank_map[valid_indices[orig_idx]] = round(percentile, 1)

    scores = []
    for i in range(n):
        if i in rank_map:
            scores.append(rank_map[i])
        else:
            scores.append(float(invalid_score))
    return scores


def _middle_rank(values, ideal_pct=60):
    """
    中等值为最优的打分：偏离理想区间越远分越低。
    ideal_pct: 理想百分位（0-100）
    """
    n = len(values)
    if n == 0:
        return []

    clean = [(i, v) for i, v in enumerate(values) if v is not None and v > 0]
    if not clean:
        return [50.0] * n

    sorted_vals = sorted(clean, key=lambda x: x[1])
    m = len(sorted_vals)

    rank = {}
    for pos, (orig_idx, _) in enumerate(sorted_vals):
        pct = (pos / (m - 1)) * 100 if m > 1 else 50
        dist = abs(pct - ideal_pct)
        score = max(100 - dist * 1.6, 15)
        rank[orig_idx] = round(score, 1)

    return [rank.get(i, 50.0) for i in range(n)]


def _build_sector_map(sector_data):
    """构建 板块名 → 涨跌幅 的映射"""
    if not sector_data:
        return {}
    return {it['name']: it['change_pct'] for it in sector_data}


def _sector_score(industry_name, sector_map):
    """
    板块热度打分：查找该股票所属行业在板块排名中的涨跌。
    找不到匹配则给基准分 50。
    """
    if not industry_name or not sector_map:
        return 50.0

    # 精确匹配
    if industry_name in sector_map:
        chg = sector_map[industry_name]
        return _chg_to_score(chg)

    # 模糊匹配
    for sec_name, chg in sector_map.items():
        if sec_name in industry_name or industry_name in sec_name:
            return _chg_to_score(chg)

    return 50.0


def _chg_to_score(chg_pct):
    """涨跌幅 → 得分（涨 3%+ → 100，跌 3%+ → 10）"""
    clamped = max(-5, min(5, chg_pct))
    return round(50 + clamped * 16.7, 1)


# ———————————————————— K线增强 ————————————————————

def _enhance_technical_with_klines(results):
    """
    对前 20 只候选股拉取 K 线，计算 RSI(14)、价格相对 MA20 位置，
    叠加到 score_technical 上。
    """
    enhanced = []
    for i, s in enumerate(results[:20]):
        try:
            bars = fetch_klines(s['code'], s['market'], days=30)
        except Exception:
            bars = []

        extra = 0
        if len(bars) >= 14:
            rsi_val = _calc_rsi([b['close'] for b in bars], 14)
            # RSI 在 30-70 之间加分，极端区域扣分
            if 30 <= rsi_val <= 70:
                extra += 5
            elif rsi_val < 30:
                extra += 3  # 超卖，潜在反弹
            else:
                extra -= 3  # 超买

        if len(bars) >= 20:
            closes = [b['close'] for b in bars]
            ma20 = sum(closes[-20:]) / 20
            latest = closes[-1]
            if latest > ma20:
                extra += 3  # 价格在均线上方，强势
            else:
                extra -= 2

        new_tech = max(0, min(100, s['score_technical'] + extra))
        s['score_technical'] = round(new_tech, 1)
        s['final_score'] = round(s['final_score'] + extra, 1)
        enhanced.append(s)

    return results


def _calc_rsi(closes, period=14):
    """计算相对强弱指标 RSI"""
    if len(closes) < period + 1:
        return 50.0
    gains = []
    losses = []
    for i in range(-period, 0):
        diff = closes[i] - closes[i - 1]
        if diff > 0:
            gains.append(diff)
            losses.append(0)
        else:
            gains.append(0)
            losses.append(abs(diff))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1 + rs))
