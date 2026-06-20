"""
数据源诊断 — 检查各个数据源返回的数据内容

运行：python scripts/diagnose_data_source.py
"""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

print("=" * 65)
print("  数据源诊断")
print("=" * 65)

# 1. 测试 akshare 涨停接口
print(f"\n{'─'*50}")
print("  [1] akshare stock_zt_pool_em")
print(f"{'─'*50}")
try:
    import akshare as ak
    df = ak.stock_zt_pool_em(date="2026-06-15")
    if df is not None and not df.empty:
        print(f"  状态: 返回 {len(df)} 行")
        print(f"  列: {list(df.columns)}")
        print(f"\n  前 3 行:")
        for i, row in df.head(3).iterrows():
            print(f"    {row.get('代码','?')} {row.get('名称','?')} 涨跌幅:{row.get('涨跌幅','?')}%")
    else:
        print(f"  状态: 返回空数据")
except Exception as e:
    print(f"  状态: 失败 - {e}")

# 2. 测试 akshare 备选接口
print(f"\n{'─'*50}")
print("  [2] akshare stock_zt_pool_previous_em")
print(f"{'─'*50}")
try:
    df2 = ak.stock_zt_pool_previous_em(date="2026-06-15")
    if df2 is not None and not df2.empty:
        print(f"  状态: 返回 {len(df2)} 行")
        print(f"  列: {list(df2.columns)}")
        for i, row in df2.head(3).iterrows():
            print(f"    {row.get('代码','?')} {row.get('名称','?')} 涨跌幅:{row.get('涨跌幅','?')}%")
    else:
        print(f"  状态: 返回空数据")
except Exception as e:
    print(f"  状态: 失败 - {e}")

# 3. 测试 mootdx
print(f"\n{'─'*50}")
print("  [3] mootdx 通达信TCP")
print(f"{'─'*50}")
try:
    from backtest.data_fetcher import fetch_limit_up_from_mootdx
    data = fetch_limit_up_from_mootdx(date="2026-06-15")
    if data:
        print(f"  状态: 返回 {len(data)} 条")
        for s in data[:5]:
            print(f"    {s['stock_code']} {s['stock_name']} 涨跌幅:{s['change_pct']}%")
    else:
        print(f"  状态: 无数据")
except Exception as e:
    print(f"  状态: 失败 - {e}")

# 4. 测试回测引擎的模拟数据生成
print(f"\n{'─'*50}")
print("  [4] 模拟数据生成器")
print(f"{'─'*50}")
try:
    from scripts.run_backtest import _generate_mock_data
    mock = _generate_mock_data("2026-06-01", "2026-06-15")
    total = sum(len(v) for v in mock.values())
    print(f"  状态: 生成 {len(mock)} 天, {total} 条")
    for d in sorted(mock.keys())[:3]:
        print(f"    {d}: {len(mock[d])} 条 (例: {mock[d][0]['stock_code']} {mock[d][0]['stock_name']})")
except Exception as e:
    print(f"  状态: 失败 - {e}")

# 5. 测试五维筛选能否通过 mock 数据
print(f"\n{'─'*50}")
print("  [5] 五维筛选测试（mock 数据）")
print(f"{'─'*50}")
try:
    from strategy.double_board_strategy import screen_stocks
    mock = _generate_mock_data("2026-06-10", "2026-06-10")
    for date, stocks in mock.items():
        passed = screen_stocks(stocks)
        print(f"  {date}: {len(passed)}/{len(stocks)} 通过筛选")
        if passed:
            print(f"    通过: {[s['stock_code'] for s in passed]}")
        rejected = [s for s in stocks if s not in passed]
        if rejected:
            for r in rejected[:3]:
                print(f"    淘汰: {r['stock_code']} {r['stock_name']} 换手{r['turnover_rate']}% 市值{r['market_cap']}亿")
except Exception as e:
    print(f"  状态: 失败 - {e}")

print(f"\n{'='*65}")
print("  诊断完成")
print(f"{'='*65}")
