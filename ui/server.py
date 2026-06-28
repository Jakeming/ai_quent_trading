"""
AI 量化交易系统 - Web UI 服务器
"""
import http.server
import json, os, subprocess, sys, time, urllib.parse, threading, re
from pathlib import Path
from datetime import datetime

from loguru import logger

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

CACHE_DIR = ROOT / "data" / "history_cache"
UI_DIR = ROOT / "ui"
SCRIPTS_DIR = ROOT / "scripts"
CONFIG_FILE = ROOT / "config.json"
PORT = 8080

DEFAULT_CONFIG = {"screening": {"first_limit_time": "10:30",
    "market_cap_min": 20.0, "market_cap_max": 500.0,
    "turnover_rate_min": 1.0, "turnover_rate_max": 15.0,
    "exclude_st": True, "max_consecutive_limit_up": 1},
    "data_source": "mootdx", "thsz_enabled": True}

_auto_ai_status = {"running": False, "total": 0, "done": 0, "current": "", "message": ""}


def load_config():
    if CONFIG_FILE.exists():
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    return dict(DEFAULT_CONFIG)


def save_config(cfg):
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def json_resp(handler, data, status=200):
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.end_headers()
    handler.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))


def read_json(path):
    if path and path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except:
            return None
    return None


def _clean_line_numbers(text):
    """清除 AI 回复中的引用标记，如 \\n5\\n、\\n3\\n5\\n、\\n10\\n，同时去掉残留换行"""
    if not text:
        return text
    return re.sub(r'\n\d+(?:\n\d+)*\n', '', text)


def start_auto_ai():
    """在后台启动自动AI分析"""
    global _auto_ai_status
    if _auto_ai_status["running"]:
        return

    _auto_ai_status = {"running": True, "total": 0, "done": 0, "current": "", "message": "准备扫描历史数据..."}

    def callback(phase, msg):
        global _auto_ai_status
        _auto_ai_status["message"] = msg
        if phase == "done":
            _auto_ai_status["running"] = False
            _auto_ai_status["done"] = _auto_ai_status["total"]

    def run():
        from ui.api_ai import auto_analyze_all
        result = auto_analyze_all(callback=callback)
        if result:
            _auto_ai_status["total"] = result.get("count", 0) + result.get("skipped", 0)
            _auto_ai_status["done"] = _auto_ai_status["total"]

    t = threading.Thread(target=run, daemon=True)
    t.start()


class APIHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(UI_DIR), **kwargs)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        params = urllib.parse.parse_qs(parsed.query)
        if path == "/api/today":
            self._today()
        elif path == "/api/history":
            self._history()
        elif path == "/api/summary":
            self._summary(params)
        elif path == "/api/config":
            json_resp(self, load_config())
        elif path == "/api/status":
            self._status()
        elif path == "/api/stock-detail":
            self._stock_detail(params)
        elif path == "/api/ai-result":
            self._ai_result(params)
        elif path == "/api/ai-auto-status":
            self._ai_auto_status()
        elif path == "/api/ai-list":
            self._ai_list(params)
        elif path == "/api/ai-stock":
            self._ai_stock(params)
        elif path == "/api/ai-platform":
            self._ai_platform(params)
        elif path == "/api/ai-platforms":
            self._ai_platforms()
        elif path.startswith("/data/") or path.startswith("/logs/"):
            self._serve_data(path)
        else:
            if path in ("", "/"):
                path = "/index.html"
            super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        content_len = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_len).decode("utf-8") if content_len else "{}"
        data = json.loads(body) if body else {}
        if path == "/api/run-pipeline":
            self._run_script("after_market.py"); return
        elif path == "/api/run-export":
            self._run_script("export_thsz.py")
        elif path == "/api/ai-analyze":
            self._ai_analyze(data)
        elif path == "/api/ai-platform-run":
            self._ai_platform_run(data)
        elif path == "/api/ai-auto-start":
            self._ai_auto_start()
        elif path == "/api/config":
            self._update_config(data)
        elif path == "/api/import-local-zt-file":
            self._import_local_zt_file()
        elif path == "/api/run-export-date-range":
            self._run_export_date_range(data)
        elif path == "/api/ai-analyze-batch-stock":
            self._ai_analyze_batch_stock()
        elif path == "/api/stock-zt-split-code":
            self._stock_zt_split_code()
        else:
            json_resp(self, {"error": "not found"}, 404)

    def _today(self):
        today = datetime.now().strftime("%Y-%m-%d")
        enriched = read_json(CACHE_DIR / f"enriched_{today}.json")
        json_resp(self, {"date": today, "stocks": enriched or [],
                         "count": len(enriched) if enriched else 0})

    def _history(self):
        files = sorted(CACHE_DIR.glob("enriched_*.json"), reverse=True)
        dates = []
        for f in files[:30]:
            d = f.stem.replace("enriched_", "")
            e = read_json(f)
            dates.append({"date": d, "count": len(e) if e else 0})
        json_resp(self, {"dates": dates})

    def _summary(self, params):
        date = params.get("date", [datetime.now().strftime("%Y-%m-%d")])[0]
        enriched = read_json(CACHE_DIR / f"enriched_{date}.json")
        json_resp(self, {"date": date, "stocks": enriched or [],
                         "count": len(enriched) if enriched else 0})

    def _status(self):
        today = datetime.now().strftime("%Y-%m-%d")
        enriched = read_json(CACHE_DIR / f"enriched_{today}.json")
        has_data = enriched is not None
        ai_status = "idle"
        ai_msg = ""
        if _auto_ai_status["running"]:
            ai_status = "running"
            ai_msg = _auto_ai_status["message"]
        elif _auto_ai_status["done"] > 0:
            ai_status = "done"
        json_resp(self, {"today": today, "has_data": has_data,
                         "stock_count": len(enriched) if enriched else 0,
                         "ai_status": ai_status, "ai_message": ai_msg})

    def _stock_detail(self, params):
        code = params.get("code", [None])[0]
        date = params.get("date", [datetime.now().strftime("%Y-%m-%d")])[0]
        if not code:
            return json_resp(self, {"error": "没有股票代码无法查询！"}, 400)
        enriched = read_json(CACHE_DIR / f"enriched_{date}.json") or []
        stock = next((s for s in enriched if s["stock_code"] == code), None)
        # 如果在请求日期未找到，尝试向前搜索
        if not stock:
            files = sorted(CACHE_DIR.glob("enriched_*.json"), reverse=True)
            for f in files:
                fdate = f.stem.replace("enriched_", "")
                if fdate <= date:
                    data = read_json(f) or []
                    stock = next((s for s in data if s["stock_code"] == code), None)
                    if stock:
                        date = fdate  # 使用实际找到数据的日期
                        logger.info(f"股票 {code} 在 {date} 找到数据（请求日期无数据）")
                        break
        if not stock:
            # 兜底：从 stock_zt 表查询
            try:
                from core.database import _get_conn
                conn = _get_conn()
                row = conn.execute(
                    "SELECT * FROM stock_zt WHERE stock_code=? AND limit_date<=? ORDER BY limit_date DESC LIMIT 1",
                    (code, date)).fetchone()
                conn.close()
                if row:
                    stock = {
                        "stock_code": row["stock_code"],
                        "stock_name": row["stock_name"],
                        "current_price": row["price"],
                        "change_pct": row["change_pct"],
                        "market_cap": round(row["market_cap"] / 1e8, 2) if row["market_cap"] else 0,
                        "circulating_market_value": round(row["market_cap"] / 1e8, 2) if row["market_cap"] else 0,
                        "turnover_rate": row["turnover_rate"],
                        "volume_ratio": 1.0,
                        "amount_yuan": row["amount"] or 0,
                        "volume_shares": row["volume"] or 0,
                        "first_limit_up_time": row["limit_final_time"],
                        "thsz_enriched": True,
                    }
                    logger.info(f"股票 {code} 从 stock_zt 表找到数据")
            except Exception as e:
                logger.warning(f"stock_zt 回退查询失败: {e}")
        if not stock:
            return json_resp(self, {"error": "not found"}, 404)
        price = stock.get("current_price", 0)
        detail = {
            "basic": {"code": stock.get("stock_code"), "name": stock.get("stock_name"),
                "price": price, "change_pct": stock.get("change_pct"),
                "market_cap": stock.get("market_cap"),
                "circulating_mv": stock.get("circulating_market_value"),
                "turnover_rate": stock.get("turnover_rate"),
                "volume_ratio": stock.get("volume_ratio"),
                "amount_yi": round(stock.get("amount_yuan", 0) / 1e8, 2),
                "first_limit_time": stock.get("first_limit_up_time"),
                "industry": stock.get("industry", "N/A"),
                "data_source": "同花顺" if stock.get("thsz_enriched") else "mootdx估算"},
            "technical": {"open": stock.get("open"), "high": stock.get("high"),
                "low": stock.get("low"), "volume_shares": stock.get("volume_shares"),
                "buy_sell_ratio": stock.get("buy_sell_ratio"),
                "amplitude": round((stock.get("high", price) - stock.get("low", price)) / max(price, 0.01) * 100, 2) if price else 0},
            "fundamental": {"pe_ratio": "N/A", "pb_ratio": "N/A", "roe": "N/A",
                "revenue_growth": "N/A", "profit_growth": "N/A",
                "note": "需接入 tushare / baostock"},
            "news": {"sentiment": "N/A", "note": "需接入财经新闻 API"},
            "ai_analysis": {"decision": "pending"}}

        # 优先从数据库读取AI分析
        from core.database import get_stock_analysis
        db_result = get_stock_analysis(code, date)
        if db_result:
            detail["ai_analysis"] = db_result
        else:
            # 删除 json_resp 404报错代码，不再抛出全局错误
            ai_cache = CACHE_DIR / f"ai_{date}_{code}.json"
            if ai_cache.exists():
                try:
                    cached = json.loads(ai_cache.read_text(encoding="utf-8"))
                    if cached.get("status") == "completed":
                        # 清洗缓存中的旧数据
                        for p in cached.get("platforms", []):
                            p["reason"] = _clean_line_numbers(p.get("reason", ""))
                            if p.get("detail"):
                                p["detail"]["risk"] = _clean_line_numbers(p["detail"].get("risk", ""))
                        detail["ai_analysis"] = cached
                except Exception:
                    pass

        turn = stock.get("turnover_rate", 0)
        cap = stock.get("market_cap", 0)
        bs = stock.get("buy_sell_ratio", 1)
        score, mx = 0, 0
        checks = []
        if 1 <= turn <= 15: score += 30; checks.append(("换手率适当", 30))
        else: checks.append(("换手率" + ("偏高" if turn > 15 else "偏低"), 0))
        mx += 30
        if 20 <= cap <= 500: score += 25; checks.append(("市值适中", 25))
        else: checks.append(("市值" + ("偏大" if cap > 500 else "偏小"), 0))
        mx += 25
        if bs and bs > 1: score += 20; checks.append(("买盘强势", 20))
        else: checks.append(("买盘一般", 0))
        mx += 20
        amp = round(price and (stock.get("high", price) - stock.get("low", price)) / price * 100, 2) if price else 0
        if 3 < amp < 15: score += 15; checks.append(("振幅合理", 15))
        else: checks.append(("振幅偏小(一字板)" if amp <= 3 else "振幅偏大", 0))
        mx += 15
        detail["technical"]["score"] = round(score / mx * 100) if mx else 0
        detail["technical"]["score_breakdown"] = checks
        json_resp(self, detail)

    def _ai_result(self, params):
        code = params.get("code", [None])[0]
        date = params.get("date", [datetime.now().strftime("%Y-%m-%d")])[0]
        if not code:
            return json_resp(self, {"error": "missing code"}, 400)
        from core.database import get_stock_status
        from ui.api_ai import get_cached_ai_result, get_status
        db_status = get_stock_status(code, date)
        mem_status = get_status(code)
        platform_status = db_status.get("platform_status", {})
        # 合并内存状态（正在运行中的）
        for k, v in mem_status.items():
            platform_status[k] = v
        db_status["platform_status"] = platform_status
        result = get_cached_ai_result(code, date)
        if result:
            result["platform_status"] = platform_status
            json_resp(self, result)
        else:
            json_resp(self, {"error": "not found"}, 404)

    def _ai_auto_status(self):
        """获取自动AI分析进度"""
        json_resp(self, _auto_ai_status)

    def _ai_list(self, params):
        """获取当天AI分析概况"""
        date = params.get("date", [datetime.now().strftime("%Y-%m-%d")])[0]
        from core.database import get_stocks_with_status
        stocks = get_stocks_with_status(date)
        json_resp(self, {"date": date, "stocks": stocks, "count": len(stocks)})

    def _ai_stock(self, params):
        """查询单只股票 AI 分析数据"""
        code = params.get("code", [None])[0]
        date = params.get("date", [datetime.now().strftime("%Y-%m-%d")])[0]
        if not code:
            return json_resp(self, {"error": "missing code"}, 400)
        from core.database import get_stock_analysis
        data = get_stock_analysis(code, date)
        if data and data.get("platforms"):
            json_resp(self, data)
        else:
            json_resp(self, {"error": "not found"}, 404)

    def _ai_platform(self, params):
        """查询单个平台分析状态"""
        platform = params.get("platform", [None])[0]
        code = params.get("code", [None])[0]
        date = params.get("date", [datetime.now().strftime("%Y-%m-%d")])[0]
        if not platform or not code:
            return json_resp(self, {"error": "missing params"}, 400)
        from ui.ai_platform import get_platform_status
        result = get_platform_status(code, platform, date)
        json_resp(self, result)

    def _ai_platforms(self):
        """返回所有可用AI平台列表"""
        from execution.browser_agent import AI_PLATFORMS
        platforms = [{"name": p.name, "display_name": p.display_name} for p in AI_PLATFORMS]
        json_resp(self, {"platforms": platforms})

    def _ai_platform_run(self, data):
        """启动单个平台分析"""
        platform = data.get("platform", "")
        code = data.get("code", "")
        date = data.get("date", datetime.now().strftime("%Y-%m-%d"))
        if not platform or not code:
            return json_resp(self, {"error": "missing params"}, 400)
        enriched = read_json(CACHE_DIR / f"enriched_{date}.json") or []
        stock = next((s for s in enriched if s["stock_code"] == code), None)
        if not stock:
            return json_resp(self, {"error": "stock data not found"}, 404)
        from ai.prompt_templates import after_close_prompt
        prompt = after_close_prompt([stock])
        json_resp(self, {"status": "started", "platform": platform, "code": code})
        import threading
        from ui.ai_platform import analyze_platform_single
        sn = stock.get("stock_name", "")
        def run():
            analyze_platform_single(platform, code, sn, prompt, date)
        t = threading.Thread(target=run, daemon=True)
        t.start()

    def _ai_analyze(self, data):
        code = data.get("code", "")
        date = data.get("date", datetime.now().strftime("%Y-%m-%d"))
        if not code:
            return json_resp(self, {"error": "missing code"}, 400)
        enriched = read_json(CACHE_DIR / f"enriched_{date}.json") or []
        stock = next((s for s in enriched if s["stock_code"] == code), None)
        if not stock:
            return json_resp(self, {"error": "stock data not found"}, 404)
        json_resp(self, {"status": "started", "code": code})
        def run():
            from ui.api_ai import analyze_stock
            analyze_stock(stock, code)
        t = threading.Thread(target=run, daemon=True)
        t.start()

    def _ai_auto_start(self):
        """手动触发自动AI分析"""
        start_auto_ai()
        json_resp(self, {"status": "started"})

    def _update_config(self, data):
        cfg = load_config()
        if "screening" in data:
            cfg["screening"].update(data["screening"])
        save_config(cfg)
        json_resp(self, {"status": "ok", "config": cfg})

    def _import_local_zt_file(self):
        """扫描目录并导入同花顺 xls 文件"""
        import glob
        from core.database import import_zt_from_xls, init_stock_zt_table

        scan_dir = str(ROOT / "data" / "thsz_export")
        init_stock_zt_table()

        xls_files = sorted(glob.glob(os.path.join(scan_dir, "*_ztTable.xls")))
        total_inserted = 0
        file_list = []
        errors = []

        for fp in xls_files:
            result = import_zt_from_xls(fp)
            if result.get("success"):
                total_inserted += result["inserted"]
                file_list.append(Path(fp).name)
            else:
                errors.append(result.get("error", "unknown"))

        json_resp(self, {
            "code": 0,
            "msg": "success" if not errors else "partial errors",
            "data": {
                "scanDir": scan_dir,
                "parsedFileCount": len(xls_files),
                "totalInsertRows": total_inserted,
                "fileList": file_list,
            },
        })

    def _run_export_date_range(self, data):
        """按日期范围批量导出涨停数据"""
        from datetime import datetime as _dt, timedelta, date as _date
        from core.database import import_zt_from_xls, init_stock_zt_table

        start_date = data.get("startDate", "")
        end_date = data.get("endDate", "")
        if not start_date or not end_date:
            return json_resp(self, {"code": 1, "msg": "missing startDate or endDate"}, 400)

        try:
            d = _dt.strptime(start_date, "%Y-%m-%d")
            end = _dt.strptime(end_date, "%Y-%m-%d")
        except:
            return json_resp(self, {"code": 1, "msg": "invalid date format, use yyyy-MM-dd"}, 400)

        # 1. 范围校验
        today = _dt.now().replace(hour=0, minute=0, second=0, microsecond=0)
        if d > today:
            return json_resp(self, {"code": 1, "msg": "startDate cannot be after today"}, 400)
        if end > today:
            end = today
        min_date = _dt(2023, 6, 25)
        if end < min_date:
            return json_resp(self, {"code": 1, "msg": "同花顺涨停分析仅支持2023年6月25日后的数据"}, 400)
        if d < min_date:
            d = min_date

        # 2. 中国法定节假日（非交易日，简版列表）
        holidays = {
            "2026-01-01", "2026-01-02", "2026-01-03",  # 元旦
            "2026-02-15", "2026-02-16", "2026-02-17", "2026-02-18", "2026-02-19", "2026-02-20", "2026-02-21",  # 春节
            "2026-04-04", "2026-04-05", "2026-04-06",  # 清明
            "2026-05-01", "2026-05-02", "2026-05-03", "2026-05-04", "2026-05-05",  # 劳动节
            "2026-06-12", "2026-06-13", "2026-06-14",  # 端午
            "2026-09-15", "2026-09-16", "2026-09-17",  # 中秋
            "2026-10-01", "2026-10-02", "2026-10-03", "2026-10-04", "2026-10-05", "2026-10-06", "2026-10-07",  # 国庆
            "2025-01-01",  # 元旦
            "2025-01-28", "2025-01-29", "2025-01-30", "2025-01-31",
            "2025-02-01", "2025-02-02", "2025-02-03", "2025-02-04",  # 春节
            "2025-04-04", "2025-04-05", "2025-04-06",  # 清明
            "2025-05-01", "2025-05-02", "2025-05-03", "2025-05-04", "2025-05-05",  # 劳动节
            "2025-05-31", "2025-06-01", "2025-06-02",  # 端午
            "2025-10-01", "2025-10-02", "2025-10-03", "2025-10-04", "2025-10-05", "2025-10-06", "2025-10-07", "2025-10-08",  # 国庆+中秋
            "2024-01-01",
            "2024-02-10", "2024-02-11", "2024-02-12", "2024-02-13", "2024-02-14", "2024-02-15", "2024-02-16", "2024-02-17",
            "2024-04-04", "2024-04-05", "2024-04-06",
            "2024-05-01", "2024-05-02", "2024-05-03", "2024-05-04", "2024-05-05",
            "2024-06-08", "2024-06-09", "2024-06-10",
            "2024-09-15", "2024-09-16", "2024-09-17",
            "2024-10-01", "2024-10-02", "2024-10-03", "2024-10-04", "2024-10-05", "2024-10-06", "2024-10-07",
            "2023-06-25", "2023-06-26", "2023-06-27", "2023-06-28", "2023-06-29", "2023-06-30",
        }

        init_stock_zt_table()
        total_days = (end - d).days + 1
        skipped_existing = 0
        skipped_weekend = 0
        skipped_holiday = 0
        imported_count = 0
        exported_count = 0
        errors = []

        dates_to_export = []

        cur = d
        while cur <= end:
            date_str = cur.strftime("%Y-%m-%d")
            weekday = cur.weekday()

            # 跳过周末
            if weekday >= 5:
                skipped_weekend += 1
                cur += timedelta(days=1)
                continue

            # 跳过节假日
            if date_str in holidays:
                skipped_holiday += 1
                cur += timedelta(days=1)
                continue

            xls_path = ROOT / "data" / "thsz_export" / f"{date_str}_ztTable.xls"
            if xls_path.exists():
                # 已有文件，直接导入
                result = import_zt_from_xls(str(xls_path))
                if result.get("success"):
                    imported_count += 1
                else:
                    errors.append(f"{date_str}: import fail")
            else:
                dates_to_export.append(date_str)

            cur += timedelta(days=1)

            # 3. 一次性批量导出（只启动一次同花顺）
            if dates_to_export:
                logger.info(f"需要同花顺批量导出的日期: {dates_to_export}")
                # 总超时 = 单日期预估耗时(约120s) * 数量 + 启动缓冲(60s)
                total_timeout = max(600, 120 * len(dates_to_export) + 60)
                try:
                    cmd = [sys.executable, str(SCRIPTS_DIR / "export_thsz.py"), "--batch"] + dates_to_export
                    result = subprocess.run(
                        cmd, cwd=str(ROOT), capture_output=True, text=True,
                        errors="replace", timeout=total_timeout)
                    logger.info(f"批量导出进程结束 rc={result.returncode}")
                    if result.stdout:
                        logger.info(f"导出脚本输出:\n{result.stdout[-2000:]}")
                    if result.stderr:
                        logger.warning(f"导出脚本错误:\n{result.stderr[-1000:]}")
                    # 逐个检查文件是否生成并导入
                    for ds in dates_to_export:
                        xls_path = ROOT / "data" / "thsz_export" / f"{ds}_ztTable.xls"
                        if xls_path.exists():
                            exported_count += 1
                            try:
                                import_zt_from_xls(str(xls_path))
                            except Exception as ie:
                                errors.append(f"{ds}: import fail {str(ie)[:50]}")
                        else:
                            errors.append(f"{ds}: xls not found")
                except subprocess.TimeoutExpired:
                    errors.append(f"batch export timeout ({total_timeout}s)")
                except Exception as e:
                    errors.append(f"batch export exception: {str(e)[:80]}")

        json_resp(self, {
            "code": 0,
            "msg": "date range export task finished",
            "data": {
                "startDate": start_date,
                "endDate": end_date,
                "totalDays": total_days,
                "skippedWeekend": skipped_weekend,
                "skippedHoliday": skipped_holiday,
                "importedExist": imported_count,
                "exportedNew": exported_count,
                "remainingToExport": len(dates_to_export) - exported_count,
                "errors": errors,
                "note": "已过滤周末和节假日，已有 xls 的直接导入，缺失的调用同花顺导出",
            },
        })

    def _run_script(self, name):
        try:
            result = subprocess.run([sys.executable, str(SCRIPTS_DIR / name)],
                cwd=str(ROOT), capture_output=True, text=True,
                errors="replace", timeout=300)
            out = result.stdout or ""
            err = result.stderr or ""
            resp = {"status": "completed", "stdout": out[-1000:],
                "stderr": err[-500:], "returncode": result.returncode}
            json_resp(self, resp)
            if name == "after_market.py" and result.returncode == 0:
                start_auto_ai()
        except subprocess.TimeoutExpired:
            json_resp(self, {"status": "timeout"}, 408)
        except Exception as e:
            json_resp(self, {"status": "error", "error": str(e)}, 500)

   

    def _serve_data(self, path):
        fp = ROOT / path.lstrip("/")
        if fp.exists() and fp.suffix in (".json", ".log", ".txt"):
            self.send_response(200)
            ct = "application/json" if fp.suffix == ".json" else "text/plain"
            self.send_header("Content-Type", ct + "; charset=utf-8")
            self.end_headers()
            self.wfile.write(fp.read_bytes())
        else:
            json_resp(self, {"error": "not found"}, 404)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    from core.database import init_db
    init_db()
    srv = http.server.HTTPServer(("0.0.0.0", PORT), APIHandler)
    logger.info("\n  AI 量化交易系统 UI\n  http://localhost:" + str(PORT) + "\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.server_close()
