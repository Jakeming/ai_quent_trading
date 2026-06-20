"""
历史数据采集器 — 从 baostock 批量下载日线数据，计算涨停列表

运行：python scripts/fetch_history.py --start 2025-01-01 --end 2026-06-15

特点：
- 使用 baostock（免费，无需注册）
- 一次性下载所有 A 股历史日线
- 自动筛选涨停股票（涨幅 ≥ 9.5%）
- 保存到本地缓存，后续回测直接使用
"""
import sys, os, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from datetime import datetime, timedelta
from loguru import logger

# 配置
STOCK_PREFIXES = ['600', '601', '603', '605', '000', '001', '002']
MAX_STOCKS = 4500
OUTPUT_DIR = os.path.join(ROOT, "data", "history_cache")


def fetch_all_limit_up_history(start_date: str, end_date: str):
    """用 baostock 获取历史涨停数据

    流程：
    1. 获取所有 A 股股票代码
    2. 对每只股票获取日线数据
    3. 筛选涨停日（涨幅≥9.5%）
    4. 按日期分组保存
    """
    try:
        import baostock as bs
        import pandas as pd
    except ImportError:
        logger.error("baostock 未安装: pip install baostock")
        return

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 登录
    bs.login()
    logger.info("baostock 登录成功")

    # 1. 获取所有股票代码
    all_stocks = []
    for prefix in STOCK_PREFIXES:
        for i in range(1000):
            code = f"{prefix}{i:03d}"
            all_stocks.append(code)
            if len(all_stocks) >= MAX_STOCKS:
                break
        if len(all_stocks) >= MAX_STOCKS:
            break

    logger.info(f"共 {len(all_stocks)} 只候选股票")

    # 2. 逐只获取日线
    limit_up_by_date = {}
    count = 0
    errors = 0

    for idx, code in enumerate(all_stocks):
        if idx > 0 and idx % 100 == 0:
            logger.info(f"进度: {idx}/{len(all_stocks)}, 发现涨停: {count}, 错误: {errors}")

        try:
            rs = bs.query_history_k_data_plus(
                f"sh.{code}" if code.startswith('6') else f"sz.{code}",
                "date,close,preClose,pctChg,turn,volume",
                start_date=start_date.replace("-", ""),
                end_date=end_date.replace("-", ""),
                frequency="d", adjustflag="2"
            )

            while rs.next():
                row = rs.get_row_data()
                d = row[0]  # date: YYYY-MM-DD
                pct = float(row[3]) if row[3] else 0
                close = float(row[1]) if row[1] else 0

                if pct >= 9.5:
                    if d not in limit_up_by_date:
                        limit_up_by_date[d] = []
                    limit_up_by_date[d].append({
                        "stock_code": code,
                        "stock_name": "",
                        "limit_up_date": d,
                        "change_pct": round(pct, 2),
                        "current_price": close,
                        "continuous_limit_up": 1,
                    })
                    count += 1

            # 每秒最多 3 次查询
            time.sleep(0.3)

        except Exception as e:
            errors += 1
            continue

    bs.logout()

    # 3. 按日期保存
    logger.info(f"采集完成: {count} 条涨停记录, 分布 {len(limit_up_by_date)} 天")

    import json
    for d, stocks in sorted(limit_up_by_date.items()):
        path = os.path.join(OUTPUT_DIR, f"limit_up_{d}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(stocks, f, ensure_ascii=False, indent=2)
        print(f"  {d}: {len(stocks)} 只涨停")

    print(f"\n数据已保存到 {OUTPUT_DIR}")
    print(f"共 {len(limit_up_by_date)} 个交易日, {count} 条记录")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="历史涨停数据采集")
    parser.add_argument("--start", default="2025-01-01", help="开始日期")
    parser.add_argument("--end", default=datetime.now().strftime("%Y-%m-%d"), help="结束日期")
    args = parser.parse_args()

    print(f"涨停数据采集: {args.start} ~ {args.end}")
    print("注意: 首次运行约需 30-60 分钟（5000 只股票 × 日线）")
    print()

    fetch_all_limit_up_history(args.start, args.end)
