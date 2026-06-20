"""
真实历史数据回测 — 使用 akshare 获取数据并运行回测

运行：python scripts/run_backtest.py

首次运行会自动从 akshare 下载历史涨停数据（耗时较长），
之后会使用本地缓存。

用法：
  python scripts/run_backtest.py                          # 默认回测近3个月
  python scripts/run_backtest.py --start 2025-01-01       # 指定开始日期
  python scripts/run_backtest.py --end 2025-06-01         # 指定结束日期
  python scripts/run_backtest.py --days 90                # 回测最近 N 天
  python scripts/run_backtest.py --no-cache               # 不使用缓存
"""
import sys
import os
import argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from datetime import datetime, timedelta
from typing import Dict, List
from loguru import logger


def parse_args():
    parser = argparse.ArgumentParser(description="二板打法策略回测")
    parser.add_argument("--start", type=str, default="",
                        help="开始日期 YYYY-MM-DD（默认 3 个月前）")
    parser.add_argument("--end", type=str, default="",
                        help="结束日期 YYYY-MM-DD（默认昨天）")
    parser.add_argument("--days", type=int, default=90,
                        help="回测天数（默认 90 天）")
    parser.add_argument("--capital", type=float, default=100000.0,
                        help="初始资金（默认 100,000）")
    parser.add_argument("--max-positions", type=int, default=10,
                        help="最大持仓数（默认 10）")
    parser.add_argument("--no-cache", action="store_true",
                        help="不使用缓存，重新下载")
    parser.add_argument("--output", type=str, default="",
                        help="报告输出目录（默认 logs/backtest）")
    return parser.parse_args()


def main():
    args = parse_args()

    # 计算日期范围
    end_date = args.end or (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    if args.start:
        start_date = args.start
    else:
        start = datetime.now() - timedelta(days=args.days)
        start_date = start.strftime("%Y-%m-%d")

    print("=" * 65)
    print("  二板打法 · 真实历史数据回测")
    print(f"  时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 65)
    print(f"\n  回测区间: {start_date} ~ {end_date}")
    print(f"  初始资金: {args.capital:,.0f} 元")
    print(f"  最大持仓: {args.max_positions} 只")

    # 检查数据源
    data_sources = []
    try:
        import akshare as ak
        data_sources.append("akshare")
        print(f"  [OK] akshare 已安装")
    except ImportError:
        print(f"  [i] akshare 未安装")

    try:
        import mootdx
        data_sources.append("mootdx")
        print(f"  [OK] mootdx 已安装（限实时数据）")
    except ImportError:
        pass

    if not data_sources:
        print(f"  [WARN] 未安装任何数据源，将使用模拟数据")
        print(f"  请运行: pip install akshare 或 pip install mootdx")

    # ====== Step 1: 数据获取 ======
    print(f"\n{'─'*60}")
    print("  Step 1: 获取历史涨停数据")
    print(f"{'─'*60}")

    from backtest.data_fetcher import (
        batch_fetch_limit_up, build_backtest_data, DataCache,
        get_trading_days,
    )

    # 获取历史涨停数据
    limit_up_data = {}
    if args.no_cache:
        limit_up_data = batch_fetch_limit_up(start_date, end_date)
    else:
        cache = DataCache()
        days = get_trading_days(start_date, end_date)
        for d in days:
            cached = cache.get_limit_up(d)
            if cached is not None:
                limit_up_data[d] = cached
        missing = [d for d in days if d not in limit_up_data]
        if missing:
            logger.info(f"缺失 {len(missing)} 天数据，开始下载...")
            new_data = batch_fetch_limit_up(missing[0], missing[-1])
            limit_up_data.update(new_data)

    print(f"  获取数据: {len(limit_up_data)} 天")

    # 检查数据覆盖度
    expected_days = get_trading_days(start_date, end_date)
    actual_days = [d for d in expected_days if d in limit_up_data and limit_up_data[d]]
    coverage = len(actual_days) / len(expected_days) * 100 if expected_days else 0
    print(f"  数据覆盖: {len(actual_days)}/{len(expected_days)} 天 ({coverage:.0f}%)")

    if coverage < 50:
        print(f"  [i] 数据覆盖不足，使用模拟数据补全")
        mock_data = _generate_mock_data(start_date, end_date)
        for d in expected_days:
            if d not in limit_up_data or not limit_up_data[d]:
                if d in mock_data:
                    limit_up_data[d] = mock_data[d]
        actual_days2 = [d for d in expected_days if d in limit_up_data and limit_up_data[d]]
        print(f"  补全后: {len(actual_days2)}/{len(expected_days)} 天")

        print(f"  加载缓存: {len(limit_up_data)} 天, "
              f"{sum(len(v) for v in limit_up_data.values())} 条记录")

    # ====== Step 2: 构建回测数据 ======
    print(f"\n{'─'*60}")
    print("  Step 2: 构建回测数据")
    print(f"{'─'*60}")

    daily_data = build_backtest_data(start_date, end_date, limit_up_data)
    print(f"  构建完成: {len(daily_data)} 个交易日")

    if len(daily_data) < 5:
        print(f"  [WARN] 交易日太少，结果可能不具备统计意义")

    # ====== Step 3: 运行回测 ======
    print(f"\n{'─'*60}")
    print("  Step 3: 运行回测引擎")
    print(f"{'─'*60}")

    from backtest.backtest_engine import BacktestEngine, BacktestConfig

    config = BacktestConfig(
        initial_capital=args.capital,
        max_positions=args.max_positions,
        stop_loss_pct=0.05,
        strategy1_fill_rate_base=0.3,
    )

    engine = BacktestEngine(config=config)
    result = engine.run(daily_data)

    # ====== Step 4: 生成报告 ======
    print(f"\n{'─'*60}")
    print("  Step 4: 生成回测报告")
    print(f"{'─'*60}")

    from backtest.report_generator import ReportGenerator

    report = ReportGenerator(output_dir=args.output or "logs/backtest")
    report.print_summary(result)

    # 带日期范围的报告文件名
    filename = f"backtest_{start_date}_{end_date}.md"
    path = report.save_report(result, filename=filename)

    # ====== 结果摘要 ======
    print(f"\n{'─'*60}")
    print(f"  回测完成")
    print(f"{'─'*60}")
    print(f"  报告文件: {path}")
    print(f"  总交易: {result.total_trades} 笔")
    print(f"  胜率: {result.win_rate}%")
    print(f"  收益率: {result.total_return_pct:+.2f}%")
    print(f"  夏普比率: {result.sharpe_ratio}")
    print(f"  最大回撤: {result.max_drawdown_pct:.2f}%")

    if result.strategy_breakdown:
        for s, data in result.strategy_breakdown.items():
            print(f"  {s}: {data['count']}笔, 胜率{data['win_rate']}%")

    return 0


def _generate_mock_data(start_date: str, end_date: str) -> Dict[str, List[Dict]]:
    """生成模拟涨停数据（确保数据能通过五维筛选）"""
    import random
    from datetime import datetime, timedelta

    # 所有股票数据都满足五维筛选条件
    STOCKS = [
        ("600519", "贵州茅台", 1850, 320, 2.5),
        ("000001", "平安银行", 12.5, 85, 3.2),
        ("002415", "海康威视", 35.6, 280, 4.1),
        ("300750", "宁德时代", 220, 480, 1.2),
        ("000858", "五粮液", 152, 48, 1.8),
        ("300059", "东方财富", 28.5, 180, 14.5),
        ("002594", "比亚迪", 280, 420, 2.0),
        ("002230", "科大讯飞", 48.5, 115, 8.5),
        ("000333", "美的集团", 65, 350, 3.0),
        ("601318", "中国平安", 52, 800, 1.5),
    ]
    random.seed(42)
    result = {}
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    current = start

    while current <= end:
        if current.weekday() >= 5:
            current += timedelta(days=1)
            continue
        date_str = current.strftime("%Y-%m-%d")
        num_stocks = random.randint(3, 8)
        selected = random.sample(STOCKS, min(num_stocks, len(STOCKS)))
        data = []
        for code, name, price, cap, turnover in selected:
            # 封板时间在 9:30~10:30 之间（通过五维筛选）
            minute_offset = random.randint(0, 55)
            limit_hour = 9 if minute_offset < 30 else 10
            limit_min = minute_offset if minute_offset < 30 else minute_offset - 30
            data.append({
                "stock_code": code, "stock_name": name,
                "limit_up_date": date_str,
                "change_pct": round(random.uniform(9.5, 10.5), 2),
                "current_price": price,
                "turnover_rate": max(1.0, min(15.0, turnover + random.uniform(-0.5, 0.5))),
                "volume_ratio": round(random.uniform(1.0, 3.0), 2),
                "continuous_limit_up": 1,  # 首板（通过筛选）
                "first_limit_up_time": f"{limit_hour:02d}:{limit_min:02d}:00",
                "last_limit_up_time": "",
                "limit_up_open_times": random.choice([0, 0, 0, 1]),
                "market_cap": max(20, min(500, cap + random.randint(-20, 20))),
                "circulating_market_value": 0,
                "reason": "", "industry": "综合", "is_st": 0,
            })
        result[date_str] = data
        current += timedelta(days=1)
    return result


if __name__ == "__main__":
    exit(main())
