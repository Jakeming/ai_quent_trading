"""
端到端集成测试：数据 → 筛选 → AI 分析 → 聚合决策 → 候选股输出

运行：python scripts/test_e2e_integration.py

注意：
- 首次运行需要 AI 平台登录（DeepSeek 应该已登录）
- 使用 mock 涨停数据（避免依赖数据源可用性）
- AI 分析仅使用 DeepSeek（已验证通过的稳定平台）
"""
import sys, os, types
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# ====== Loguru stub for sandbox ======
loguru = types.ModuleType('loguru')
class _L:
    def debug(self, *a, **kw): pass
    def info(self, *a, **kw): print(f'[INFO] {a[0] if a else ""}')
    def warning(self, *a, **kw): pass
    def error(self, *a, **kw): pass
    def success(self, *a, **kw): pass
    def exception(self, *a, **kw): pass
    def critical(self, *a, **kw): pass
    def remove(self): pass
    def add(self, *a, **kw): pass
loguru.logger = _L()
sys.modules['loguru'] = loguru

import json, time
from datetime import datetime

print("=" * 70)
print("  AI 量化交易系统 · 端到端集成测试")
print(f"  时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print("=" * 70)

# ====== Step 1: Mock Data (模拟涨停数据) ======
print(f"\n{'─'*60}")
print("  [Step 1/5] 加载数据")
print(f"{'─'*60}")

MOCK_LIMIT_UP_DATA = [
    {"stock_code": "600519", "stock_name": "贵州茅台", "change_pct": 10.0,
     "current_price": 1850.0, "turnover_rate": 2.5, "volume_ratio": 1.8,
     "continuous_limit_up": 1, "first_limit_up_time": "09:35:00",
     "market_cap": 320.0, "is_st": 0, "reason": "白酒板块走强", "industry": "白酒"},
    {"stock_code": "000001", "stock_name": "平安银行", "change_pct": 10.02,
     "current_price": 12.50, "turnover_rate": 3.2, "volume_ratio": 2.1,
     "continuous_limit_up": 1, "first_limit_up_time": "09:42:00",
     "market_cap": 85.0, "is_st": 0, "reason": "", "industry": "银行"},
    {"stock_code": "002415", "stock_name": "海康威视", "change_pct": 9.98,
     "current_price": 35.60, "turnover_rate": 4.1, "volume_ratio": 1.5,
     "continuous_limit_up": 1, "first_limit_up_time": "10:15:00",
     "market_cap": 280.0, "is_st": 0, "reason": "AI概念", "industry": "安防"},
    {"stock_code": "300750", "stock_name": "宁德时代", "change_pct": 10.01,
     "current_price": 220.0, "turnover_rate": 1.2, "volume_ratio": 1.1,
     "continuous_limit_up": 1, "first_limit_up_time": "09:58:00",
     "market_cap": 480.0, "is_st": 0, "reason": "新能源利好", "industry": "电池"},
    {"stock_code": "000858", "stock_name": "五粮液", "change_pct": 9.97,
     "current_price": 152.0, "turnover_rate": 1.8, "volume_ratio": 1.3,
     "continuous_limit_up": 1, "first_limit_up_time": "10:00:00",
     "market_cap": 48.0, "is_st": 0, "reason": "消费复苏", "industry": "白酒"},
    {"stock_code": "300059", "stock_name": "东方财富", "change_pct": 19.99,
     "current_price": 28.50, "turnover_rate": 14.5, "volume_ratio": 5.0,
     "continuous_limit_up": 1, "first_limit_up_time": "09:32:00",
     "market_cap": 180.0, "is_st": 0, "reason": "券商板块", "industry": "金融"},
    {"stock_code": "002594", "stock_name": "比亚迪", "change_pct": 10.0,
     "current_price": 280.0, "turnover_rate": 2.0, "volume_ratio": 1.6,
     "continuous_limit_up": 1, "first_limit_up_time": "09:45:00",
     "market_cap": 420.0, "is_st": 0, "reason": "新能源汽车", "industry": "汽车"},
]

print(f"  加载 {len(MOCK_LIMIT_UP_DATA)} 只涨停股票数据")

# ====== Step 2: 五维筛选 ======
print(f"\n{'─'*60}")
print("  [Step 2/5] 五维技术面筛选")
print(f"{'─'*60}")

from strategy.double_board_strategy import screen_stocks, ScreeningCriteria

criteria = ScreeningCriteria()
candidates = screen_stocks(MOCK_LIMIT_UP_DATA, criteria)

print(f"  原始数据: {len(MOCK_LIMIT_UP_DATA)} 只")
print(f"  通过筛选: {len(candidates)} 只")

passed_codes = {s['stock_code'] for s in candidates}
rejected = [s for s in MOCK_LIMIT_UP_DATA if s['stock_code'] not in passed_codes]
print(f"  淘汰: {len(rejected)} 只")
for s in rejected:
    reasons = []
    cap = s.get('market_cap', 0) or 0
    turnover = s.get('turnover_rate', 0) or 0
    if cap < criteria.market_cap_min or cap > criteria.market_cap_max:
        reasons.append(f"市值{cap:.0f}亿")
    if turnover < criteria.turnover_rate_min or turnover > criteria.turnover_rate_max:
        reasons.append(f"换手{turnover}%")
    print(f"    - {s['stock_code']} {s['stock_name']}: {'; '.join(reasons)}")

print(f"\n  候选股列表:")
for s in candidates:
    print(f"    {s['stock_code']} {s['stock_name']}  (市值{s['market_cap']:.0f}亿, 换手{s['turnover_rate']}%)")

# ====== Step 3: AI 分析 ======
print(f"\n{'─'*60}")
print("  [Step 3/5] AI 并行分析（使用 DeepSeek）")
print(f"{'─'*60}")

from ai.prompt_templates import after_close_prompt
from execution.browser_agent import BrowserAgent
from ai.decision_maker import parse_json_from_response, AiOpinion

prompt = after_close_prompt(candidates)
print(f"\n  提示词长度: {len(prompt)} 字符")
print(f"  AI 平台: DeepSeek (已验证通过的稳定平台)")
print()

agent = BrowserAgent(headless=False)

try:
    agent.init()
    print("  浏览器已启动，正在向 DeepSeek 提问...")
    print("  (如果未登录，请在 90 秒内手动登录)")
    print()

    response = agent.ask("deepseek", prompt)

    if not response:
        print("  [FAIL] 未获取到 AI 回复")
        exit(1)

    print(f"\n  原始回复长度: {len(response)} 字符")

    # 解析 JSON
    parsed = parse_json_from_response(response)

    if parsed and "candidates" in parsed:
        opinions = []
        for c in parsed["candidates"]:
            op = AiOpinion(
                platform="deepseek",
                stock_code=c.get("stock_code", ""),
                suggestion=c.get("suggestion", "中性"),
                score=c.get("overall_score", 50),
                reason=c.get("reason", ""),
                raw_response=response,
            )
            opinions.append(op)
            print(f"\n  {op.stock_code}: {op.suggestion} (评分: {op.score})")
            print(f"    {op.reason[:120]}")
    else:
        print(f"\n  无法解析结构化回复，尝试从文本提取...")
        print(f"  回复前 200 字: {response[:200]}")

finally:
    agent.close()

# ====== Step 4: 决策聚合 ======
print(f"\n{'─'*60}")
print("  [Step 4/5] 决策聚合")
print(f"{'─'*60}")

from ai.decision_maker import aggregate_by_stock, aggregate_weighted, aggregate_majority

if parsed and "candidates" in parsed:
    # 三种聚合策略同时运行，对比结果
    dec_weighted = aggregate_by_stock(opinions, method="weighted")
    dec_majority = aggregate_by_stock(opinions, method="majority")

    print(f"\n  策略一：评分加权")
    for code, dec in dec_weighted.items():
        print(f"    {code}: {dec.final_suggestion} (置信度: {dec.confidence}, 加权均分: {dec.avg_score})")

    print(f"\n  策略二：多数投票")
    for code, dec in dec_majority.items():
        print(f"    {code}: {dec.final_suggestion} (置信度: {dec.confidence}, {dec.positive_count}/{dec.total_count} 推荐)")

    # 汇总推荐买入的股票
    approved_weighted = [code for code, d in dec_weighted.items() if d.final_suggestion == "买入"]
    approved_majority = [code for code, d in dec_majority.items() if d.final_suggestion == "买入"]
    print(f"\n  评分加权推荐: {approved_weighted or '(无)'}")
    print(f"  多数投票推荐: {approved_majority or '(无)'}")

else:
    print("  无法聚合（缺少结构化数据）")

# ====== Step 5: 策略集成 ======
print(f"\n{'─'*60}")
print("  [Step 5/5] 策略系统集成")
print(f"{'─'*60}")

from strategy.double_board_strategy import DoubleBoardStrategy
from core.state_machine import stock_states, StockState

# 重置状态
stock_states.reset()

# 初始化策略
strategy = DoubleBoardStrategy()

# 运行筛选
strategy.run_screening(MOCK_LIMIT_UP_DATA)

print(f"  策略候选股: {len(strategy.candidates)} 只")

# 注入 AI 筛选结果（取两种策略的交集）
if parsed and "candidates" in parsed:
    approved = list(set(approved_weighted + approved_majority))
    if approved:
        strategy.filter_by_ai(approved)
        print(f"  AI 筛选通过: {approved}")
        print(f"  最终候选股: {len(strategy.candidates)} 只")

        print(f"\n{'='*70}")
        print(f"  ✅ 明日交易计划")
        print(f"{'='*70}")
        for stock in strategy.candidates:
            code = stock["stock_code"]
            name = stock["stock_name"]
            price = stock.get("current_price", 0)
            limit_price = round(price * 1.10, 2)
            print(f"\n  {code} {name}")
            print(f"    现价: {price} 元")
            print(f"    策略一挂单价: {limit_price} 元 (9:15-9:16)")
            print(f"    策略二区间: {round(price*1.03,2)} - {round(price*1.05,2)} 元")
            print(f"    止损价: {round(price*0.95,2)} 元")
    else:
        print("  AI 推荐买入: 无（今日不交易）")
else:
    print("  跳过策略集成（无法获取结构化 AI 分析）")

print(f"\n{'='*70}")
print(f"  端到端集成测试完成")
print(f"{'='*70}")
