"""
验证 baostock 1 分钟 K 线数据是否可用

运行：python scripts/test_minute_data.py

测试 603803（3月10日涨停股）是否能取到当天的 5 分钟 K 线
如果成功，可以从中提取封板时间
"""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import baostock as bs

# 登录
bs.login()
print("baostock 登录成功")

# 测试 603803 在 2026-03-10 的 1 分钟 K 线
code = 'sh.603803'  # 上海股票用 sh. 前缀
date = '2026-03-10'

rs = bs.query_history_k_data_plus(
    code,
    "date,time,open,high,low,close,volume",
    start_date=date,
    end_date=date,
    frequency="5",
    adjustflag="2"
)

print(f"\n查询: {code} {date} 1分钟K线")
count = 0
first_limit_bar = None
limit_price = 0

# 先获取前收盘价（用日线）
rs_daily = bs.query_history_k_data_plus(
    code, "date,close,preClose",
    start_date=date,
    end_date=date,
    frequency="d", adjustflag="2"
)
while rs_daily.next():
    row = rs_daily.get_row_data()
    close = float(row[1]) if row[1] else 0
    pre_close = float(row[2]) if row[2] else 0
    limit_price = round(pre_close * 1.10, 2) if pre_close > 0 else round(close / 1.10, 2)
    print(f"  前收盘: {pre_close}, 涨停价: {limit_price}")

print(f"\n  时间       开盘    最高    最低    收盘   触及涨停?")
print(f"  {'─'*55}")

# 先检查第一根 K 线是否开盘即涨停（集合竞价已封板）
first_bar = None
first_bar_time = ""

while rs.next():
    row = rs.get_row_data()
    bar_time = row[1]
    o = float(row[2]) if row[2] else 0
    h = float(row[3]) if row[3] else 0
    l = float(row[4]) if row[4] else 0
    c = float(row[5]) if row[5] else 0
    count += 1

    if first_bar is None:
        first_bar = o
        ts = bar_time.strip()
        first_bar_time = f"{ts[8:10]}:{ts[10:12]}:{ts[12:14]}" if len(ts) >= 14 else "09:15:00"

    # 判断封板
    is_limit = ""
    if first_limit_bar is None:
        if o >= limit_price and count == 1:
            # 第一根 K 线开盘即涨停（集合竞价已封板）
            first_limit_bar = "09:15:00"
            is_limit = "← 开盘封板!"
        elif h >= limit_price:
            # 盘中触及涨停
            ts = bar_time.strip()
            hh = ts[8:10] if len(ts) >= 14 else ts[:2]
            mm = ts[10:12] if len(ts) >= 14 else ts[2:4]
            ss = ts[12:14] if len(ts) >= 14 else ts[4:6]
            first_limit_bar = f"{hh}:{mm}:{ss}"
            is_limit = "← 盘中封板!"

    if count <= 5 or is_limit:
        print(f"  {bar_time}  {o:>8.2f} {h:>8.2f} {l:>8.2f} {c:>8.2f}  {is_limit}")

if first_limit_bar:
    print(f"\n  ✅ 首次封板时间: {first_limit_bar}")
    print(f"  在 10:30 之前: {'✅' if first_limit_bar < '10:30:00' else '❌'}")
else:
    print(f"\n  ❌ 未触及涨停价 {limit_price}")

print(f"\n  共 {count} 根 1 分钟 K 线")
bs.logout()
