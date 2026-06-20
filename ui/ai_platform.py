"""
独立平台 AI 分析模块

每个 AI 平台独立分析、独立保存、独立回传。
与旧版 analyze_stock() 共存，不修改旧代码。
"""
import json, os, sys, time, threading, shutil
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

CACHE_DIR = ROOT / "data" / "history_cache"
PROFILES_DIR = ROOT / "data" / "browser_profile"
_PLATFORM_STATUS = {}  # { "platform_code": "pending"|"running"|"done"|"fail" }


def get_platform_status(stock_code: str, platform: str, date: str = None) -> dict:
    """获取单个平台的分析状态"""
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")
    from core.database import _get_conn
    conn = _get_conn()
    row = conn.execute(
        "SELECT status, suggestion, overall_score FROM ai_analysis "
        "WHERE stock_code=? AND analysis_date=? AND platform=?",
        (stock_code, date, platform)
    ).fetchone()
    conn.close()
    mem_key = f"{stock_code}_{platform}_{date}"
    mem_status = _PLATFORM_STATUS.get(mem_key, "")
    if row:
        return {
            "status": row["status"],
            "suggestion": row["suggestion"],
            "overall_score": row["overall_score"],
            "memory_status": mem_status,
        }
    return {"status": "none", "suggestion": "", "overall_score": 0, "memory_status": mem_status}


def analyze_platform_single(
    platform_name: str,
    stock_code: str,
    stock_name: str,
    prompt: str,
    date: str,
    headless: bool = False,
) -> dict:
    """分析单个 AI 平台，保存结果到 DB，返回结果"""
    from execution.browser_agent import AI_PLATFORMS
    from ai.handlers import create_handler
    from ai.decision_maker import parse_json_from_response, extract_suggestion_from_text
    from core.database import save_platform_result
    from selenium import webdriver

    config = next((p for p in AI_PLATFORMS if p.name == platform_name), None)
    if not config:
        return {"platform": platform_name, "success": False, "error": "未知平台"}

    mem_key = f"{stock_code}_{platform_name}_{date}"
    _PLATFORM_STATUS[mem_key] = "running"

    print(f"[独立AI] 开始 {config.display_name} 分析 {stock_name}({stock_code})...")

    # 准备 Chrome profile
    pdir = str(PROFILES_DIR / platform_name)
    default_profile = os.path.join(pdir, "Default")
    if not os.path.exists(default_profile):
        src = str(PROFILES_DIR / "Default")
        if os.path.exists(src):
            os.makedirs(pdir, exist_ok=True)
            shutil.copytree(src, default_profile, ignore=shutil.ignore_patterns(
                "Cache", "Code Cache", "GPUCache", "Service Worker", "Crashpad"))

    # 检测 cookie
    cookie_file = os.path.join(default_profile, "Network", "Cookies")
    if os.path.exists(cookie_file):
        ck_size = os.path.getsize(cookie_file)
        print(f"[独立AI] {config.display_name} Cookie: {ck_size} bytes")
    else:
        print(f"[独立AI] {config.display_name} Cookie 不存在")

    # 初始化 DB 记录
    save_platform_result(stock_code, stock_name, date, platform_name,
                         "", 0, 0, 0, 0, "", "", "", "running")

    # 启动 Chrome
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
        driver.get(config.url)
        time.sleep(3)

        # 注入剪贴板脚本
        nc_path = Path(__file__).parent / "nowclipboard.js"
        if nc_path.exists():
            driver.execute_script(nc_path.read_text(encoding="utf-8"))

        # 创建 handler 并执行
        handler = create_handler(config)
        r = handler.execute(driver, prompt, timeout=90)

        if not r.success or not r.opinion:
            save_platform_result(stock_code, stock_name, date, platform_name,
                                 "", 0, 0, 0, 0, "", "", "", "fail")
            _PLATFORM_STATUS[mem_key] = "fail"
            return {"platform": platform_name, "success": False, "error": r.error}

        # 解析 JSON 回复
        detail = {}
        cleaned_json = ""
        try:
            parsed = parse_json_from_response(r.raw_text)
            if parsed and "candidates" in parsed and len(parsed["candidates"]) > 0:
                c = parsed["candidates"][0]
                detail = {
                    "overall_score": c.get("overall_score", 0),
                    "fundamental_score": c.get("fundamental_score", 0),
                    "technical_score": c.get("technical_score", 0),
                    "sentiment_score": c.get("sentiment_score", 0),
                    "risk": c.get("risk", ""),
                }
                ai_reason = c.get("reason", "").strip()
                if ai_reason:
                    r.opinion.reason = ai_reason
                cleaned_json = json.dumps(parsed, ensure_ascii=False, indent=2)
        except Exception:
            pass

        ov = detail.get("overall_score", 0)
        fs = detail.get("fundamental_score", 0)
        ts = detail.get("technical_score", 0)
        ss = detail.get("sentiment_score", 0)
        risk = detail.get("risk", "")
        save_raw = cleaned_json if cleaned_json else r.raw_text

        # 保存到 DB
        save_platform_result(stock_code, stock_name, date, platform_name,
                             r.opinion.suggestion, ov, fs, ts, ss,
                             r.opinion.reason, risk, save_raw, "done")

        # 二次验证
        try:
            time.sleep(2)
            from core.database import get_stock_analysis
            verify = get_stock_analysis(stock_code, date)
            if verify:
                plat_list = [p for p in verify.get("platforms", []) if p["name"] == platform_name]
                if plat_list:
                    print(f"[独立AI] {config.display_name} DB 写入验证通过")
                else:
                    print(f"[WARN] {config.display_name} DB 验证未找到平台记录")
            else:
                print(f"[WARN] {config.display_name} DB 回读为空")
        except Exception as ve:
            print(f"[WARN] {config.display_name} DB 验证异常: {ve}")

        _PLATFORM_STATUS[mem_key] = "done"
        print(f"[独立AI] {config.display_name} 分析完成 ({ov}分)")

        return {
            "platform": platform_name,
            "success": True,
            "suggestion": r.opinion.suggestion,
            "detail": detail,
            "reason": r.opinion.reason,
        }

    except Exception as e:
        save_platform_result(stock_code, stock_name, date, platform_name,
                             "", 0, 0, 0, 0, "", "", "", "fail")
        _PLATFORM_STATUS[mem_key] = "fail"
        print(f"[独立AI] {config.display_name} 异常: {e}")
        return {"platform": platform_name, "success": False, "error": str(e)[:80]}

    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass
