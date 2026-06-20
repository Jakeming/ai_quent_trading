"""
回测系统测试 — 用模拟数据验证二板打法策略

运行：python scripts/test_backtest.py

使用模拟的 60 个交易日数据测试回测引擎、指标计算、报告生成。
"""
import sys, os, types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

loguru = types.ModuleType('loguru')
class _L:
    def debug(self, *a, **kw): pass
    def info(self, *a, **kw): print(f'  [INFO] {a[0] if a else ""}')
    def warning(self, *a, **kw): pass
    def error(self, *a, **kw): pass
    def success(self, *a, **kw): pass
    def exception(self, *a, **kw): pass
    def critical(self, *a, **kw): pass
    def remove(self): pass
    def add(self, *a, **kw): pass
loguru.logger = _L()
sys.modules['loguru'] = loguru

import random
from datetime import datetime, timedelta

print("=" * 65)
print("  回测系统测试")
print(f"  时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print("=" * 65)

# ====== 生成模拟数据 ======
print(f"\n{'─'*50}")
print("  [1] 生成模拟历史数据")
print(f"{'─'*50}")

# 模拟 60 个交易日
STOCK_POOL = [
    ("600519", "贵州茅台"), ("000001", "平安银行"), ("002415", "海康威视"),
    ("300750", "宁德时代"), ("000858", "五粮液"), ("300059", "东方财富"),
    ("002594", "比亚迪"), ("600036", "招商银行"), ("002230", "科大讯飞"),
    ("000333", "美的集团"), ("601318", "中国平安"), ("002475", "立讯精密"),
    ("300124", "汇川技术"), ("000568", "泸州老窖"), ("002371", "北方华创"),
]

random.seed(42)
daily_data = []
current_date = datetime(2025, 6, 1)

for day in range(60):
    if current_date.weekday() >= 5:  # 跳过周末
        current_date += timedelta(days=1)
        continue

    date_str = current_date.strftime("%Y-%m-%d")

    # 每天随机 3-15 只股票涨停
    num_limit_up = random.randint(3, 15)
    limit_up_stocks = random.sample(STOCK_POOL, min(num_limit_up, len(STOCK_POOL)))

    limit_up_data = []
    prices = {}
    minute_data = {}

    for code, name in limit_up_stocks:
        base_price = random.uniform(10, 500)
        change_pct = round(random.uniform(9.5, 10.5), 2)
        turnover = round(random.uniform(0.5, 15.0), 2)
        vol_ratio = round(random.uniform(0.8, 5.0), 2)
        cap = round(random.uniform(20, 500), 0)
        limit_time_hour = random.choice([9, 10, 11, 13, 14])
        limit_time_min = random.randint(0, 59)
        limit_time = f"{limit_time_hour:02d}:{limit_time_min:02d}:00"

        stock = {
            "stock_code": code,
            "stock_name": name,
            "change_pct": change_pct,
            "current_price": base_price,
            "turnover_rate": turnover,
            "volume_ratio": vol_ratio,
            "continuous_limit_up": 1,
            "first_limit_up_time": limit_time,
            "market_cap": cap,
            "is_st": 0,
            "reason": "",
            "industry": "综合",
        }
        limit_up_data.append(stock)
        prices[code] = base_price

        # 模拟分钟线（5 分钟 K 线）
        bars = []
        limit_price = round(base_price * 1.10, 2)
        for m in range(0, 240, 5):
            hour = 9 + m // 60
            minute = m % 60
            if hour >= 15:
                break

            progress = m / 240.0
            intraday_high = base_price + (limit_price - base_price) * min(progress + 0.1, 1.0)
            intraday_low = base_price + (limit_price - base_price) * max(progress - 0.05, 0)

            from backtest.backtest_engine import BarData
            bars.append(BarData(
                date=date_str,
                stock_code=code,
                open=round(base_price + (limit_price - base_price) * progress, 2),
                high=round(intraday_high, 2),
                low=round(intraday_low, 2),
                close=round(base_price + (limit_price - base_price) * min(progress + 0.02, 1.0), 2),
                volume=random.uniform(10000, 10000000),
                turnover_rate=turnover,
                pre_close=base_price,
            ))
        minute_data[code] = bars

    daily_data.append({
        "date": date_str,
        "limit_up": limit_up_data,
        "prices": prices,
        "minute_data": minute_data,
    })

    current_date += timedelta(days=1)

print(f"  生成 {len(daily_data)} 个交易日数据")
print(f"  股票池: {len(STOCK_POOL)} 只")
total_stocks = sum(len(d["limit_up"]) for d in daily_data)
print(f"  总涨停事件: {total_stocks} 次")

# ====== 运行回测 ======
print(f"\n{'─'*50}")
print("  [2] 运行回测")
print(f"{'─'*50}")

from backtest.backtest_engine import BacktestEngine, BacktestConfig

config = BacktestConfig(
    initial_capital=100000.0,
    max_positions=10,
    stop_loss_pct=0.05,
    strategy1_fill_rate_base=0.25,
)

engine = BacktestEngine(config=config)
result = engine.run(daily_data)

# ====== 生成报告 ======
print(f"\n{'─'*50}")
print("  [3] 生成报告")
print(f"{'─'*50}")

from backtest.report_generator import ReportGenerator

report = ReportGenerator()
report.print_summary(result)
report_path = report.save_report(result)

print(f"\n{'─'*50}")
print(f"  回测系统测试完成")
print(f"{'─'*50}")
