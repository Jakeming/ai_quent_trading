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
            self._run_script("after_market.py")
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
            return json_resp(self, {"error": "missing code"}, 400)
        enriched = read_json(CACHE_DIR / f"enriched_{date}.json") or []
        stock = next((s for s in enriched if s["stock_code"] == code), None)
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

        # 优先从数据库读取
        from core.database import get_stock_analysis
        db_result = get_stock_analysis(code, date)
        if db_result:
            detail["ai_analysis"] = db_result
        else:
            # 兜底：JSON 缓存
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
                except:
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
            json_resp(self, db_status)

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
            json_resp(self, {"status": "none", "code": code, "date": date})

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

    def _run_script(self, name):
        try:
            result = subprocess.run([sys.executable, str(SCRIPTS_DIR / name)],
                cwd=str(ROOT), capture_output=True, text=True, timeout=300)
            resp = {"status": "completed", "stdout": result.stdout[-1000:],
                "stderr": result.stderr[-500:], "returncode": result.returncode}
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
