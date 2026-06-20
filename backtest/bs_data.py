"""
baostock 数据查询器 — 带风控（频率限制 + 缓存）
"""
import time, os, json
from pathlib import Path
from datetime import datetime

MIN_QUERY_INTERVAL = 0.35
CACHE_DIR = Path(__file__).parent.parent / "data" / "baostock_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

_last_query_time = 0
_query_count_today = 0
_max_queries_per_day = 50000

def rate_limit():
    global _last_query_time, _query_count_today
    _query_count_today += 1
    if _query_count_today > _max_queries_per_day:
        raise RuntimeError("单日查询超限")
    elapsed = time.time() - _last_query_time
    if elapsed < MIN_QUERY_INTERVAL:
        time.sleep(MIN_QUERY_INTERVAL - elapsed)
    _last_query_time = time.time()

def _cache_path(code, date, dtype):
    return CACHE_DIR / f"{code}_{date}_{dtype}.json"

def _cache_get(code, date, dtype):
    path = _cache_path(code, date, dtype)
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def _cache_set(code, date, dtype, data):
    path = _cache_path(code, date, dtype)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)

def query_daily(code, date):
    """获取个股日线"""
    cached = _cache_get(code, date, "day")
    if cached:
        return cached
    rate_limit()
    try:
        import baostock
        rs = baostock.query_history_k_data_plus(
            code, "date,open,high,low,close,preClose,pctChg,volume",
            start_date=date, end_date=date, frequency="d", adjustflag="2")
        while rs.next():
            r = rs.get_row_data()
            result = {"open": float(r[1]) or 0, "high": float(r[2]) or 0,
                      "low": float(r[3]) or 0, "close": float(r[4]) or 0,
                      "preClose": float(r[5]) or 0, "pctChg": float(r[6]) or 0,
                      "volume": float(r[7]) or 0}
            _cache_set(code, date, "day", result)
            return result
    except Exception as e:
        print(f"  [WARN] baostock日线查询失败 {code}: {e}")
    return None

def query_minute(code, date, freq="5"):
    """获取分钟K线"""
    cached = _cache_get(code, date, f"min{freq}")
    if cached:
        return cached
    rate_limit()
    try:
        import baostock
        rs = baostock.query_history_k_data_plus(
            code, "date,time,open,high,low,close,volume",
            start_date=date, end_date=date, frequency=freq, adjustflag="2")
        bars = []
        while rs.next():
            r = rs.get_row_data()
            bars.append({"time": r[1], "open": float(r[2]) or 0, "high": float(r[3]) or 0,
                         "low": float(r[4]) or 0, "close": float(r[5]) or 0, "volume": float(r[6]) or 0})
        if bars:
            _cache_set(code, date, f"min{freq}", bars)
        return bars
    except Exception as e:
        print(f"  [WARN] baostock分钟线查询失败 {code}: {e}")
    return []

def query_first_limit_time(code, date, limit_price):
    """查询首次封板时间"""
    bars = query_minute(code, date, freq="5")
    if not bars:
        return ""
    first = bars[0]
    ts = first["time"]
    if first["open"] >= limit_price:
        return "09:15:00"  # 集合竞价封板
    for bar in bars:
        if bar["high"] >= limit_price:
            ts = bar["time"]
            hh = ts[8:10] if len(ts) >= 14 else ts[:2]
            mm = ts[10:12] if len(ts) >= 14 else ts[2:4]
            ss = ts[12:14] if len(ts) >= 14 else ts[4:6]
            return f"{hh}:{mm}:{ss}"
    return ""

def enrich_candidates(candidates, date):
    """批量补全候选股数据"""
    import baostock
    baostock.login()
    try:
        for stock in candidates:
            code = str(stock["stock_code"]).zfill(6)
            stock["stock_code"] = code
            prefix = "sh." if code.startswith(("6","9")) else "sz."
            bs_code = f"{prefix}{code}"

            daily = query_daily(bs_code, date)
            if daily:
                limit_price = round(daily["preClose"] * 1.10, 2)
                stock["current_price"] = daily["close"]
            else:
                limit_price = 0

            if limit_price > 0:
                t = query_first_limit_time(bs_code, date, limit_price)
                if t:
                    stock["first_limit_up_time"] = t
    finally:
        baostock.logout()
    return candidates
