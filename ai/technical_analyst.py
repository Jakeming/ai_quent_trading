"""
技术面分析师 — 封板质量与技术指标分析

基于已有的涨停数据做技术面判断：
- 封板时间早晚（越早越强）
- 开板次数（越少越强）
- 换手率与量比（适度放量为佳）
- 封单金额（如有数据）
"""
from typing import Dict, List, Optional
from dataclasses import dataclass


@dataclass
class TechnicalScore:
    """技术面评分"""
    stock_code: str
    stock_name: str
    board_quality: float = 0.0      # 封板质量 0-100
    volume_health: float = 0.0      # 量能健康度 0-100
    momentum_score: float = 0.0     # 动量评分 0-100
    overall: float = 0.0            # 综合技术评分 0-100
    details: List[str] = None       # 分析细节


def calculate_technical_score(stock: Dict) -> TechnicalScore:
    """基于规则计算技术面评分

    不依赖 AI，直接用已有数据计算初筛分数
    AI 分析时可以引用此评分作为参考

    Args:
        stock: 股票数据字典（含涨停数据）

    Returns:
        技术面评分
    """
    score = TechnicalScore(
        stock_code=stock.get("stock_code", ""),
        stock_name=stock.get("stock_name", ""),
        details=[],
    )

    # 1. 封板质量评分（0-100）
    board_score = 50.0
    first_time = stock.get("first_limit_up_time", "15:00")

    # 封板时间越早越好
    if first_time and isinstance(first_time, str):
        hour = 15
        try:
            parts = first_time.split(":")
            hour = int(parts[0])
            minute = int(parts[1])
            time_val = hour * 60 + minute
            # 9:30=570, 10:30=630, 14:57=897
            if time_val <= 570:
                board_score = 95  # 开盘秒板
            elif time_val <= 600:
                board_score = 85  # 9:30-10:00
            elif time_val <= 630:
                board_score = 75  # 10:00-10:30
            elif time_val <= 690:
                board_score = 60  # 10:30-11:30
            elif time_val <= 780:
                board_score = 45  # 午盘
            else:
                board_score = 30  # 尾盘封板
        except:
            pass

    # 开板次数越少越好
    open_times = stock.get("limit_up_open_times", 0) or 0
    if open_times == 0:
        board_score = min(board_score + 5, 100)
    elif open_times <= 2:
        board_score -= 10
    elif open_times <= 5:
        board_score -= 20
    else:
        board_score -= 30

    score.board_quality = max(0, min(100, board_score))
    score.details.append(
        f"封板质量: {score.board_quality:.0f}/100 "
        f"(封板时间={first_time}, 开板次数={open_times})"
    )

    # 2. 量能健康度评分（0-100）
    volume_score = 50.0
    turnover = stock.get("turnover_rate", 0) or 0
    vol_ratio = stock.get("volume_ratio", 0) or 0

    # 换手率：1-5% 最佳，5-10% 可接受，10-15% 偏高，>15% 分歧大
    if 1 <= turnover <= 5:
        volume_score = 85
    elif 5 < turnover <= 10:
        volume_score = 70
    elif 10 < turnover <= 15:
        volume_score = 50
    elif turnover > 15:
        volume_score = 30
    elif turnover < 1:
        volume_score = 40  # 换手过低，流动性差

    # 量比：1.5-3 最佳
    if 1.5 <= vol_ratio <= 3:
        volume_score = min(volume_score + 10, 100)
    elif vol_ratio > 5:
        volume_score -= 10  # 量比过高可能是出货

    score.volume_health = max(0, min(100, volume_score))
    score.details.append(
        f"量能健康度: {score.volume_health:.0f}/100 "
        f"(换手率={turnover}%, 量比={vol_ratio})"
    )

    # 3. 动量评分（0-100）
    # 连续涨停天数 + 涨停板当日涨幅
    consecutive = stock.get("continuous_limit_up", 1) or 1
    if consecutive == 1:
        momentum = 70  # 首板
    elif consecutive == 2:
        momentum = 85  # 二板（我们的目标）
    elif consecutive >= 3:
        momentum = 60  # 三板及以上，风险增大

    score.momentum_score = momentum
    score.details.append(
        f"动量评分: {score.momentum_score:.0f}/100 "
        f"(连续涨停={consecutive}天)"
    )

    # 综合评分
    score.overall = round(
        score.board_quality * 0.4
        + score.volume_health * 0.35
        + score.momentum_score * 0.25
    )

    return score


def build_technical_prompt_section(stock: Dict) -> str:
    """构建技术面分析提示段落

    Args:
        stock: 股票数据字典

    Returns:
        技术面分析引导文本
    """
    ts = calculate_technical_score(stock)

    return f"""
【技术面分析维度 — {stock.get('stock_code', '?')} {stock.get('stock_name', '?')}】
基于量化规则计算的初步评分（供参考）：
- 封板质量: {ts.board_quality:.0f}/100
- 量能健康度: {ts.volume_health:.0f}/100
- 动量评分: {ts.momentum_score:.0f}/100
- 综合技术评分: {ts.overall:.0f}/100

请结合你的技术分析经验，判断：
1. 今日封板质量是否真实（是否存在尾盘偷袭封板？）
2. 换手率和量比是否健康（是否过度放量？）
3. 明天该股冲击二板的概率有多大？
"""
