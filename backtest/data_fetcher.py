"""历史数据获取器"""
from typing import List, Dict
from datetime import datetime, timedelta
from pathlib import Path
from loguru import logger

STOCK_NAMES = {
    "600519": "贵州茅台", "000001": "平安银行", "002415": "海康威视",
    "300750": "宁德时代", "000858": "五粮液", "300059": "东方财富",
    "002594": "比亚迪", "600036": "招商银行", "002230": "科大讯飞",
    "000333": "美的集团", "601318": "中国平安", "002475": "立讯精密",
    "300124": "汇川技术", "000568": "泸州老窖", "002371": "北方华创",
    "600900": "长江电力", "601166": "兴业银行", "000651": "格力电器",
    "002714": "牧原股份", "300274": "阳光电源", "601012": "隆基绿能",
    "600809": "山西汾酒", "000725": "京东方A", "002304": "洋河股份",
    "601899": "紫金矿业", "600028": "中国石化", "601857": "中国石油",
    "600941": "中国移动", "688981": "中芯国际", "600690": "海尔智家",
    "600052": "浙江广厦", "600105": "永鼎股份", "600110": "诺德股份",
    "600206": "有研新材", "600228": "返利科技", "600545": "卓郎智能",
    "600888": "新疆众和", "601636": "旗滨集团", "603042": "华脉科技",
    "603166": "福达股份", "603169": "兰石重装", "603191": "望变电气",
    "603318": "水发燃气", "000777": "中核科技", "002047": "宝鹰股份",
    "002160": "常铝股份", "002194": "武汉凡谷", "002217": "合力泰",
    "002515": "金字火腿", "002058": "威尔泰", "002346": "柘中股份",
    "002782": "可立克", "000034": "神州数码",
    "600026": "中远海能", "600176": "中国巨石", "600237": "铜峰电子",
    "600353": "旭光电子", "600420": "国药现代", "600571": "信雅达",
    "600589": "广东榕泰", "600601": "方正科技", "600666": "奥瑞德",
    "600698": "湖南天雁", "600705": "中航产融", "600712": "南宁百货",
    "600722": "金牛化工", "600780": "通宝能源", "600796": "钱江生化",
    "600841": "动力新科", "600864": "哈投股份", "600936": "广西广电",
    "601010": "文峰股份", "601218": "吉鑫科技", "601388": "怡球资源",
    "601518": "吉林高速", "601929": "吉视传媒", "603003": "龙宇股份",
    "603188": "亚邦股份", "603360": "百傲化学", "603377": "东方时尚",
    "603595": "东尼电子", "603626": "科森科技", "603779": "威龙股份",
    "603843": "正平股份", "603887": "城地香江", "603890": "春秋电子",
    "603895": "天永智能", "603900": "莱绅通灵", "600397": "安源煤业",
    "605166": "聚合顺", "600679": "上海凤凰", "000048": "京基智农",
    "600378": "昊华科技", "600552": "凯盛科技", "600676": "交运股份",
    "600707": "彩虹股份", "600876": "洛阳玻璃", "601117": "中国化学",
    "603002": "宏昌电子", "603020": "爱普股份", "603115": "海星股份",
    "603139": "康惠制药", "603261": "立航科技", "603324": "盛剑环境",
    "603458": "勘设股份", "603685": "晨丰科技", "603701": "德宏股份",
    "603887": "城地香江", "603895": "天永智能", "605118": "力鼎光电",
    "000050": "深天马A", "000100": "TCL科技", "000672": "上峰水泥",
    "000725": "京东方A", "000777": "中核科技", "000811": "冰轮环境",
    "000823": "超声电子", "001223": "欧克科技", "001282": "三联锻造",
    "001326": "联域股份", "001339": "智微智能", "002080": "中材科技",
    "002106": "莱宝高科", "002141": "贤丰控股", "002161": "远望谷",
    "002201": "正威新材", "002254": "泰和新材", "002404": "嘉欣丝绸",
    "002491": "通鼎互联", "002579": "中京电子", "002741": "光华科技",
    "002828": "贝肯能源", "002906": "华阳集团", "002916": "深南电路",
    "002918": "蒙娜丽莎", "002938": "鹏鼎控股", "002989": "中天精装",
    "603186": "华正新材", "603283": "赛腾股份", "603285": "键邦股份",
    "603601": "再升科技", "603618": "杭电股份", "603637": "镇海股份",
    "603773": "沃格光电", "603880": "南卫股份", "603929": "亚翔集成",
    "603976": "正川股份", "603989": "艾华集团", "600186": "莲花控股",
    "600192": "长城电工", "600397": "安源煤业", "600579": "中化装备",
    "600673": "东阳光", "600707": "彩虹股份", "600876": "洛阳玻璃",
    "603324": "盛剑环境", "603261": "立航科技",
}


def _get_stock_name(code):
    return STOCK_NAMES.get(code, code)


_columns_printed = False


def fetch_limit_up_history(date):
    """获取涨停数据（mootdx）"""
    try:
        from mootdx.quotes import Quotes
        import pandas as pd
    except ImportError:
        logger.warning("mootdx not installed")
        return []

    try:
        client = Quotes.factory(market='std')
        codes = [f"{p}{i:03d}" for p in ['600','601','603','605','000','001','002'] for i in range(1000)]
        result = []
        for i in range(0, len(codes), 100):
            q = client.quotes(symbol=codes[i:i+100])
            if q is None or not isinstance(q, pd.DataFrame) or q.empty:
                continue
            global _columns_printed
            if not _columns_printed:
                _columns_printed = True
                logger.info(f"mootdx columns: {list(q.columns)}")
            for _, r in q.iterrows():
                try:
                    code = str(r.get('code',''))
                    price = float(r.get('price',0) or 0)
                    last = float(r.get('last_close',0) or 0)
                    if last <= 0 or price <= 0:
                        continue
                    pct = (price - last) / last * 100
                    if pct < 9.5:
                        continue
                    cz = code.zfill(6)
                    vol = float(r.get('vol',0) or 0)       # volume (shou, 1shou=100shares)
                    amount = float(r.get('amount',0) or 0)  # amount (yuan)
                    s_vol = float(r.get('s_vol',0) or 0)    # sell volume (shou)
                    b_vol = float(r.get('b_vol',0) or 0)    # buy volume (shou)

                    # Estimate turnover_rate and market_cap
                    # vol in shou -> shares_traded = vol * 100
                    # turnover_pct = amount_yi / circ_mv_yi * 100
                    shares_traded = vol * 100
                    amount_yi = amount / 1e8
                    if price < 8:
                        ratio_mcap = 30
                    elif price < 15:
                        ratio_mcap = 25
                    elif price < 30:
                        ratio_mcap = 20
                    elif price < 60:
                        ratio_mcap = 18
                    else:
                        ratio_mcap = 15
                    est_circ_mv = round(max(amount_yi * ratio_mcap, 5.0), 2)
                    circ_shares = est_circ_mv * 1e8 / price
                    est_turnover = round(shares_traded / circ_shares * 100, 2)
                    est_turnover = min(est_turnover, 30.0)
                    bs_ratio = round(b_vol / s_vol, 2) if s_vol > 0 else 1.0

                    result.append({
                        "stock_code": cz, "stock_name": _get_stock_name(cz),
                        "limit_up_date": date or "", "change_pct": round(pct, 2),
                        "current_price": price, "turnover_rate": min(est_turnover, 30),
                        "volume_ratio": bs_ratio, "continuous_limit_up": 1,
                        "first_limit_up_time": "09:30:00", "last_limit_up_time": "",
                        "limit_up_open_times": 0, "market_cap": est_circ_mv,
                        "circulating_market_value": est_circ_mv, "reason": "",
                        "industry": "", "is_st": 0,
                        "open": float(r.get('open',0) or 0), "high": float(r.get('high',0) or 0),
                        "low": float(r.get('low',0) or 0), "volume_shares": int(vol),
                        "amount_yuan": int(amount), "buy_volume": int(b_vol),
                        "sell_volume": int(s_vol), "buy_sell_ratio": bs_ratio,
                    })
                except:
                    continue
        if result:
            logger.success(f"mootdx {len(result)} limit-ups")
        return result
    except Exception as e:
        logger.warning(f"mootdx failed: {e}")
        return []


def get_trading_days(start_date, end_date):
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    days = []
    cur = start
    while cur <= end:
        if cur.weekday() < 5:
            days.append(cur.strftime("%Y-%m-%d"))
        cur += timedelta(days=1)
    return days


def batch_fetch_limit_up(start_date, end_date):
    cache_dir = Path(__file__).parent.parent / "data" / "history_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    result = {}
    for d in get_trading_days(start_date, end_date):
        cf = cache_dir / f"limit_up_{d}.json"
        if cf.exists():
            import json
            result[d] = json.loads(cf.read_text(encoding="utf-8"))
            continue
        if d == datetime.now().strftime("%Y-%m-%d"):
            data = fetch_limit_up_history(d)
            if data:
                import json
                cf.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                result[d] = data
            else:
                result[d] = []
        else:
            result[d] = []
    return result


def build_backtest_data(start_date, end_date, limit_up_data=None):
    if limit_up_data is None:
        limit_up_data = batch_fetch_limit_up(start_date, end_date)
    daily = []
    for date in sorted(limit_up_data.keys()):
        stocks = limit_up_data.get(date, [])
        if not stocks:
            continue
        prices = {s["stock_code"]: s.get("current_price", 0) for s in stocks if s.get("current_price", 0) > 0}
        daily.append({"date": date, "limit_up": stocks, "prices": prices, "minute_data": {}})
    return daily


# ============ 同花顺数据集成 ============

def try_parse_thsz_xls(filepath):
    """解析同花顺导出XLS，提取涨停股真实数据

    支持两种导出格式自动检测：
    - 旧格式: 代码,名称,涨幅,现价,涨跌,换手,振幅,...总金额,总市值,流通市值,总手
    - 新格式: 代码,名称,价格,涨幅,流通市值,...,换手%,成交额,成交量
    """
    import re
    try:
        with open(filepath, "rb") as f:
            raw = f.read()
    except (FileNotFoundError, PermissionError):
        return {}

    try:
        text = raw.decode("gbk", errors="replace")
    except Exception:
        return {}

    records = re.split(r'(?=S[PHZ]\d{6})', text)
    result = {}
    for record in records:
        if not record.strip() or '代码' in record:
            continue
        parts = record.strip().split('	')
        m = re.match(r'(SH|SZ)(\d{6})', parts[0])
        if not m:
            continue
        try:
            code = m.group(2)
            # 自动检测格式：parts[2]含%为旧格式(涨幅)，否则新格式(价格)
            is_old = '%' in parts[2].strip()
            if is_old:
                result[code] = {
                    "stock_code": code, "stock_name": parts[1].strip(),
                    "current_price": float(parts[3]),
                    "change_pct": float(parts[2].replace('%', '')),
                    "turnover_rate": float(parts[5].replace('%', '')),
                    "amount_yuan": int(float(parts[8])),
                    "total_mcap_yuan": int(float(parts[9])),
                    "circ_mcap_yuan": int(float(parts[10])),
                    "volume_shares": int(float(parts[11])),
                }
            else:
                # 新格式parts[4]="71.10亿"，转为元
                mcap_str = parts[4].strip().replace('亿', '')
                circ_mv = float(mcap_str) * 1e8
                result[code] = {
                    "stock_code": code, "stock_name": parts[1].strip(),
                    "current_price": float(parts[2]),
                    "change_pct": float(parts[3].replace('%', '').replace('+', '')),
                    "turnover_rate": float(parts[13].replace('%', '')),
                    "amount_yuan": int(float(parts[14])),
                    "total_mcap_yuan": int(circ_mv),
                    "circ_mcap_yuan": int(circ_mv),
                    "volume_shares": int(float(parts[15])),
                }
        except (ValueError, IndexError):
            continue
    return result


def merge_thsz_into_mootdx(mootdx_stocks, thsz_data):
    """用同花顺真实值(mcap, turnover)覆盖mootdx估算值
    
    - 两源共有: 使用同花顺真实数据
    - 仅同花顺: 添加新条目
    - 仅mootdx: 保留估算值
    """
    if not thsz_data:
        return mootdx_stocks

    thsz_codes = set(thsz_data.keys())
    md_map = {s["stock_code"]: s for s in mootdx_stocks}
    md_codes = set(md_map.keys())
    merged = []

    for code in md_codes:
        s = dict(md_map[code])
        t = thsz_data.get(code)
        if t:
            s["turnover_rate"] = t["turnover_rate"]
            s["market_cap"] = round(t["circ_mcap_yuan"] / 1e8, 2)
            s["circulating_market_value"] = round(t["circ_mcap_yuan"] / 1e8, 2)
            s["total_market_cap"] = round(t["total_mcap_yuan"] / 1e8, 2)
            s["thsz_enriched"] = True
        else:
            s["thsz_enriched"] = False
        merged.append(s)

    for code in sorted(thsz_codes - md_codes):
        t = thsz_data[code]
        s = {
            "stock_code": code, "stock_name": t["stock_name"],
            "limit_up_date": "", "change_pct": t["change_pct"],
            "current_price": t["current_price"],
            "turnover_rate": t["turnover_rate"],
            "volume_ratio": 1.0, "continuous_limit_up": 1,
            "first_limit_up_time": "09:30:00", "last_limit_up_time": "",
            "limit_up_open_times": 0,
            "market_cap": round(t["circ_mcap_yuan"] / 1e8, 2),
            "circulating_market_value": round(t["circ_mcap_yuan"] / 1e8, 2),
            "total_market_cap": round(t["total_mcap_yuan"] / 1e8, 2),
            "reason": "", "industry": "", "is_st": 0,
            "open": t["current_price"], "high": t["current_price"],
            "low": t["current_price"],
            "volume_shares": t["volume_shares"] // 100,
            "amount_yuan": t["amount_yuan"],
            "buy_volume": 0, "sell_volume": 0, "buy_sell_ratio": 1.0,
            "thsz_enriched": True,
        }
        merged.append(s)

    shared = len(thsz_codes & md_codes)
    new = len(thsz_codes - md_codes)
    logger.info(f"thsz enriched: {shared} shared + {new} new = {shared+new} total")
    return merged


def find_thsz_export(today):
    """查找thsz_export目录中的同花顺导出文件"""
    base = Path(__file__).parent.parent / "data" / "thsz_export"
    if not base.exists():
        return None
    for pat in ["*zt*.xls", "*ZT*.xls", "*.xls"]:
        files = sorted(base.glob(pat))
        if files:
            return str(files[0])
    return None
