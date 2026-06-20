"""
基本面分析师 — 构建基本面分析所需的上下文

通过提示词引导 AI 从公开信息中提取基本面数据：
- 所属行业景气度
- 市值规模与估值
- 财务健康度（营收、利润、负债等）
- 近期公告与新闻

注意：AI 浏览器模式下，AI 会自行搜索获取这些数据。
"""
from typing import Dict, List, Optional
from dataclasses import dataclass


@dataclass
class FundamentalContext:
    """基本面上下文"""
    stock_code: str
    stock_name: str
    industry: str = ""
    market_cap: float = 0.0
    pe_ratio: float = 0.0
    revenue_growth: float = 0.0
    profit_growth: float = 0.0
    debt_ratio: float = 0.0
    news_catalyst: str = ""
    risk_factors: List[str] = None


def build_fundamental_prompt_section(stock: Dict) -> str:
    """构建基本面分析提示段落

    插入到完整提示词中，引导 AI 关注基本面维度

    Args:
        stock: 股票数据字典

    Returns:
        基本面分析引导文本
    """
    return f"""
【基本面分析维度 — 股票 {stock.get('stock_code', '?')} {stock.get('stock_name', '?')}】
请重点关注以下基本面维度：
1. 行业属性：{stock.get('industry', '未知')} 行业当前景气度如何？
2. 市值规模：流通市值 {stock.get('circulating_market_value', '?')} 亿元，总市值 {stock.get('market_cap', '?')} 亿元
3. 涨停原因：{stock.get('reason', '未说明')}，是否属于实质性利好？
4. 若涨停原因未说明，请自行判断可能的炒作逻辑
"""


def parse_fundamental_from_response(text: str) -> FundamentalContext:
    """从 AI 回复中提取基本面信息（兜底方案）

    Args:
        text: AI 的文本回复

    Returns:
        解析出的基本面上下文
    """
    ctx = FundamentalContext(
        stock_code="",
        stock_name="",
    )
    return ctx
