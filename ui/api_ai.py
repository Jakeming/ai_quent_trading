"""
AI 分析 API — 并行策略 + 数据库存储
"""
import json, os, sys, time, ctypes, threading, shutil
from pathlib import Path
from datetime import datetime

with open(Path(__file__).parent / "nowclipboard.js") as _f:
    NC = _f.read()

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
CACHE_DIR = ROOT / "data" / "history_cache"
PROFILES_DIR = ROOT / "data" / "browser_profile"
U32 = ctypes.windll.user32; K32 = ctypes.windll.kernel32
_STATUS = {}
_AUTO_RUNNING = False


def set_clipboard(text):
    CF_UNICODETEXT = 13; GMEM_MOVEABLE = 0x0002
    for _ in range(5):
        if U32.OpenClipboard(0): break
        time.sleep(0.3)
    else: return False
    U32.EmptyClipboard()
    data = (text + "\0").encode("utf-16-le")
    h = K32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    if not h: U32.CloseClipboard(); return False
    p = K32.GlobalLock(h)
    if not p: K32.GlobalFree(h); U32.CloseClipboard(); return False
    ctypes.memmove(p, data, len(data))
    K32.GlobalUnlock(h); U32.SetClipboardData(CF_UNICODETEXT, h)
    U32.CloseClipboard(); return True


def get_cached_ai_result(code, date=None):
    if date is None: date = datetime.now().strftime("%Y-%m-%d")
    path = CACHE_DIR / f"ai_{date}_{code}.json"
    if path.exists():
        try: return json.loads(path.read_text(encoding="utf-8"))
        except: return None
    return None


def save_ai_result(code, date, result):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"ai_{date}_{code}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


def get_status(code):
    return _STATUS.get(code, {})


def analyze_platform(platform, stock_code, prompt, date, stock_name="", headless=False):
    from ai.handlers import create_handler
    from selenium import webdriver
    from core.database import save_platform_result
    handler = create_handler(platform)
    print("[AI] " + platform.display_name + " 创建处理器完成")
    _STATUS[stock_code][platform.name] = "running"
    save_platform_result(stock_code, stock_name, date, platform.name,
                         "", 0, 0, 0, 0, "", "", "", "running")

    pdir = str(PROFILES_DIR / platform.name)
    default_profile = os.path.join(pdir, "Default")
    if not os.path.exists(default_profile):
        src = str(PROFILES_DIR / "Default")
        if os.path.exists(src):
            os.makedirs(pdir, exist_ok=True)
            shutil.copytree(src, default_profile, ignore=shutil.ignore_patterns(
                "Cache", "Code Cache", "GPUCache", "Service Worker", "Crashpad"))

    cookie_file = os.path.join(default_profile, "Network", "Cookies")
    if os.path.exists(cookie_file):
        ck_size = os.path.getsize(cookie_file)
        print("[AI] " + platform.display_name + " Cookie: " + str(ck_size) + " bytes")
        if ck_size < 100:
            print("[AI] " + platform.display_name + " Cookie过小，可能需要重新登录")
    else:
        print("[AI] " + platform.display_name + " Cookie不存在，需要登录")

    opts = webdriver.ChromeOptions()
    opts.add_argument("--user-data-dir=" + pdir)
    if headless:
        opts.add_argument("--headless=new")
        opts.add_argument("--window-size=1280,800")
    else:
        opts.add_argument("--start-maximized")
    driver = None
    try:
        driver = webdriver.Chrome(options=opts)
        driver.get(platform.url); time.sleep(3)
        driver.execute_script(NC)
        r = handler.execute(driver, prompt, timeout=90)
        if r.success and r.opinion:
            r.opinion.stock_code = stock_code
            detail = {}
            cleaned_json = ""  # 清洗后的纯 JSON
            try:
                from ai.decision_maker import parse_json_from_response
                parsed = parse_json_from_response(r.raw_text)
                if parsed and "candidates" in parsed and len(parsed["candidates"]) > 0:
                    c = parsed["candidates"][0]
                    detail = {"overall_score": c.get("overall_score", 0),
                              "fundamental_score": c.get("fundamental_score", 0),
                              "technical_score": c.get("technical_score", 0),
                              "sentiment_score": c.get("sentiment_score", 0),
                              "risk": c.get("risk", "")}
                    ai_reason = c.get("reason", "").strip()
                    if ai_reason:
                        r.opinion.reason = ai_reason
                    # 3.8 数据清理：保存纯 JSON 格式到 raw_response
                    cleaned_json = json.dumps(parsed, ensure_ascii=False, indent=2)
            except:
                pass
            ov = detail.get("overall_score", 0)
            fs = detail.get("fundamental_score", 0)
            ts = detail.get("technical_score", 0)
            ss = detail.get("sentiment_score", 0)
            risk = detail.get("risk", "")
            save_raw = cleaned_json if cleaned_json else r.raw_text
            save_platform_result(stock_code, stock_name, date, platform.name,
                                 r.opinion.suggestion, ov, fs, ts, ss,
                                 r.opinion.reason, risk, save_raw, "done")
            try:
                from core.database import get_stock_analysis
                time.sleep(2)
                verify = get_stock_analysis(stock_code, date)
                if verify:
                    plat_list = [p for p in verify.get("platforms", []) if p["name"] == platform.name]
                    if plat_list and plat_list[0].get("detail", {}).get("overall_score", 0) == ov:
                        print("[AI] " + platform.display_name + " DB验证通过")
                    else:
                        print("[WARN] " + platform.display_name + " DB回读不完整，重新保存")
                        save_platform_result(stock_code, stock_name, date, platform.name,
                                             r.opinion.suggestion, ov, fs, ts, ss,
                                             r.opinion.reason, risk, r.raw_text, "done")
                else:
                    print("[WARN] " + platform.display_name + " DB回读为空，重新保存")
                    save_platform_result(stock_code, stock_name, date, platform.name,
                                         r.opinion.suggestion, ov, fs, ts, ss,
                                         r.opinion.reason, risk, r.raw_text, "done")
            except Exception as ve:
                print("[WARN] " + platform.display_name + " DB验证异常: " + str(ve))
            _STATUS[stock_code][platform.name] = "done"
            return {"platform": platform.name, "suggestion": r.opinion.suggestion,
                    "reason": r.opinion.reason, "success": True, "detail": detail}
        save_platform_result(stock_code, stock_name, date, platform.name,
                             "", 0, 0, 0, 0, "", "", "", "fail")
        _STATUS[stock_code][platform.name] = "fail"
        return {"platform": platform.name, "error": r.error, "success": False}
    except Exception as e:
        save_platform_result(stock_code, stock_name, date, platform.name,
                             "", 0, 0, 0, 0, "", "", "", "fail")
        _STATUS[stock_code][platform.name] = "fail"
        return {"platform": platform.name, "error": str(e)[:80], "success": False}
    finally:
        if driver:
            try: driver.quit()
            except: pass


def analyze_stock(stock_data, stock_code, callback=None, stock_name="", headless=False):
    from ai.prompt_templates import after_close_prompt
    from ai.decision_maker import AiOpinion, aggregate
    from execution.browser_agent import AI_PLATFORMS
    from core.database import save_aggregated_result, init_platform_records

    date = datetime.now().strftime("%Y-%m-%d")
    if callback: callback("prompt", "构建分析提示词...")
    prompt = after_close_prompt([stock_data])

    try:
        from selenium import webdriver
    except ImportError:
        result = {"status": "error", "error": "Selenium not installed",
            "code": stock_code, "date": date, "platforms": [],
            "aggregated": {"final_suggestion": "N/A", "confidence": "N/A", "reason": "pip install selenium"}}
        return result

    sn = stock_name or stock_data.get("stock_name", "")
    _STATUS[stock_code] = {p.name: "pending" for p in AI_PLATFORMS}
    init_platform_records(stock_code, sn, date, [p.name for p in AI_PLATFORMS])

    results = [None] * len(AI_PLATFORMS)
    threads = []

    def run_platform(i, platform):
        print("\n--- 启动 " + platform.display_name + " 分析 ---")
        results[i] = analyze_platform(platform, stock_code, prompt, date, sn, headless)

    for i, platform in enumerate(AI_PLATFORMS):
        print("[AI] 准备启动 " + platform.display_name + " (" + str(i+1) + "/5)")
        t = threading.Thread(target=run_platform, args=(i, platform), daemon=True)
        threads.append(t); t.start()
        if i < len(AI_PLATFORMS) - 1:
            print("[AI] 等待5秒后启动下一个平台...")
            time.sleep(5)

    for t in threads:
        t.join(timeout=240)

    opinions = []
    errors = []
    for r in results:
        if r and r.get("success"):
            opinions.append(AiOpinion(platform=r["platform"], stock_code=stock_code,
                suggestion=r["suggestion"], score=r.get("detail", {}).get("overall_score", 0),
                reason=r.get("reason","")))
        elif r:
            errors.append({"platform": r["platform"], "error": r.get("error","")})

    if callback: callback("aggregating", "聚合分析结果...")
    decision = aggregate(opinions, method="weighted")
    save_aggregated_result(stock_code, sn, date, decision.final_suggestion,
                           decision.confidence, decision.avg_score,
                           decision.positive_count, decision.total_count,
                           decision.method_used)
    result = {"status": "completed", "code": stock_code, "date": date,
        "timestamp": time.time(),
        "platforms": [{"name": r["platform"], "suggestion": r["suggestion"],
            "reason": r.get("reason",""), "detail": r.get("detail", {})}
            for r in results if r and r.get("success")],
        "aggregated": {"final_suggestion": decision.final_suggestion,
            "confidence": decision.confidence, "avg_score": decision.avg_score,
            "positive_count": decision.positive_count, "total_count": decision.total_count,
            "method_used": decision.method_used}, "errors": errors}
    save_ai_result(stock_code, date, result)
    return result


def auto_analyze_all(callback=None):
    """扫描所有历史 + 今日数据，逐只分析未完成的股票"""
    global _AUTO_RUNNING
    if _AUTO_RUNNING:
        print("[自动AI] 已有分析任务在运行，跳过")
        return {"status": "already_running"}
    _AUTO_RUNNING = True

    from core.database import get_stock_analysis

    # 1. 收集所有历史 + 今日 enriched 文件
    files = sorted(CACHE_DIR.glob("enriched_*.json"), reverse=True)
    if not files:
        print("[自动AI] 无历史数据")
        _AUTO_RUNNING = False
        return {"status": "no_data"}

    # 2. 构建待分析列表（按日期倒序，今日优先）
    pending = []
    skipped = 0
    seen = set()  # 去重：同一只股票只分析最近一次
    for f in files:
        date = f.stem.replace("enriched_", "")
        try:
            stocks = json.loads(f.read_text(encoding="utf-8"))
        except:
            continue
        for s in stocks:
            code = s.get("stock_code", "")
            if code in seen:
                continue
            seen.add(code)
            # 检查 DB 是否有完整数据
            existing = get_stock_analysis(code, date)
            if existing and existing.get("status") == "completed" and len(existing.get("platforms", [])) >= 5:
                skipped += 1
                continue
            pending.append({"data": s, "code": code, "date": date})

    total = len(pending)
    print(f"[自动AI] 待分析 {total} 只，已有数据跳过 {skipped} 只")

    if not pending:
        if callback: callback("done", f"全部已有数据 ({skipped}只)")
        _AUTO_RUNNING = False
        return {"status": "done", "count": 0, "skipped": skipped}

    if callback: callback("start", f"AI分析 {total} 只 ({skipped}只已有数据)")

    # 3. 逐只分析
    for i, item in enumerate(pending):
        code = item["code"]
        name = item["data"].get("stock_name", "")
        print(f"[自动AI] ({i+1}/{total}) {name}({code})...")
        if callback: callback("progress", f"({i+1}/{total}) {name}")
        try:
            analyze_stock(item["data"], code, stock_name=name, headless=True)
        except Exception as e:
            print(f"[自动AI] {name} 分析失败: {e}")

    print(f"[自动AI] 完成 {total} 只股票分析")
    if callback: callback("done", f"完成 {total} 只 ({skipped}只已有数据)")
    _AUTO_RUNNING = False
    return {"status": "done", "count": total, "skipped": skipped}


def extract_suggestion(text):
    t = text.lower()
    if any(k in t for k in ["强烈推荐", "强烈看好", "强烈建议"]): return "强烈推荐"
    if any(k in t for k in ["推荐", "看好", "建议买入", "可以买入"]): return "推荐"
    if any(k in t for k in ["不推荐", "不看好", "回避", "不建议"]): return "不推荐"
    if any(k in t for k in ["中性", "观望", "等待", "谨慎"]): return "中性"
    return "中性"
