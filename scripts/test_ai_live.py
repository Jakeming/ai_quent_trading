"""
AI 分析流程 — 真实浏览器逐步测试

在 Windows 上运行: python scripts/test_ai_live.py
每步实际打开 Chrome 浏览器，可观察每个环节
"""
import sys, os, time, json
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

CACHE_DIR = ROOT / "data" / "history_cache"
PROFILES_DIR = ROOT / "data" / "browser_profile"

# ANSI colors
G = "\033[92m"  # green
Y = "\033[93m"  # yellow
R = "\033[91m"  # red
B = "\033[94m"  # blue
N = "\033[0m"   # reset


def log(step, msg, status="ok"):
    icon = {"ok": "✅", "warn": "⚠️ ", "err": "❌", "info": "ℹ️ ", "step": "🔹"}[status]
    color = {"ok": G, "warn": Y, "err": R, "info": B, "step": B}[status]
    print(f"  {icon} {color}{msg}{N}")


def wait_for_user(msg="按 Enter 继续..."):
    input(f"\n  {Y}⏸ {msg}{N}")


def run_flow():
    print(f"\n{'='*60}")
    print(f"  AI 分析流程 — 真实浏览器测试")
    print(f"  每步都会打开 Chrome，请观察浏览器行为")
    print(f"{'='*60}\n")

    # 选择平台
    platforms = ["deepseek", "kimi", "tongyi", "yiyan", "doubao"]
    names = {"deepseek": "DeepSeek", "kimi": "Kimi", "tongyi": "通义千问",
             "yiyan": "文心一言", "doubao": "豆包"}
    urls = {"deepseek": "https://chat.deepseek.com/", "kimi": "https://kimi.com/",
            "tongyi": "https://www.qianwen.com/chat/", "yiyan": "https://yiyan.baidu.com/",
            "doubao": "https://www.doubao.com/chat/"}

    print(f"{B}可测试平台:{N}")
    for i, p in enumerate(platforms):
        print(f"  {i+1}. {names[p]} ({p})")

    choice = input(f"\n选择平台 (1-5，直接 Enter=1): ").strip()
    idx = int(choice) - 1 if choice.isdigit() and 1 <= int(choice) <= 5 else 0
    platform = platforms[idx]
    pname = names[platform]

    code = input(f"股票代码 (Enter=603177): ").strip() or "603177"
    print()

    # =========================================================
    # Step 1: 构建 prompt
    # =========================================================
    print(f"{B}{'='*50}{N}")
    log("step", f"Step 1/12: 构建 prompt — {pname}({code})")
    print(f"{B}{'='*50}{N}")

    from ai.prompt_templates import after_close_prompt
    from execution.browser_agent import AI_PLATFORMS

    # 获取股票数据
    date = time.strftime("%Y-%m-%d")
    enriched_file = CACHE_DIR / f"enriched_{date}.json"
    if not enriched_file.exists():
        # 用最近的
        files = sorted(CACHE_DIR.glob("enriched_*.json"), reverse=True)
        if files:
            enriched_file = files[0]
            log("warn", f"今日无数据，使用 {enriched_file.name}")
        else:
            log("err", "无股票数据文件，请先运行收盘采集")
            return

    with open(enriched_file, encoding="utf-8") as f:
        stocks = json.load(f)
    stock = next((s for s in stocks if s["stock_code"] == code), None)
    if not stock:
        log("err", f"未找到股票 {code}")
        return

    prompt = after_close_prompt([stock])
    log("ok", f"prompt 构建完成 ({len(prompt)} 字符)")
    log("info", f"prompt 前100字: {prompt[:100]}...")
    wait_for_user()

    # =========================================================
    # Step 2: 登录状态检测（实际打开浏览器）
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", f"Step 2/12: 登录状态检测 — 打开 {pname}")
    print(f"{B}{'='*50}{N}")
    log("info", f"即将打开 Chrome 访问 {urls[platform]}")
    log("info", f"浏览器配置目录: {PROFILES_DIR / platform}")
    wait_for_user("观察浏览器是否已登录。如未登录请手动登录，完成后按 Enter")

    # 用 Selenium 实际检测
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from ai.handlers.base import BaseHandler
    from execution.browser_agent import AiPlatform

    config = next((p for p in AI_PLATFORMS if p.name == platform), None)
    if not config:
        log("err", f"未找到平台配置: {platform}")
        return

    # 准备 profile
    pdir = str(PROFILES_DIR / platform)
    default_profile = os.path.join(pdir, "Default")
    if not os.path.exists(default_profile):
        src = os.path.join(str(PROFILES_DIR / "Default"), "Default")
        if os.path.exists(src):
            import shutil
            os.makedirs(pdir, exist_ok=True)
            shutil.copytree(src, default_profile, ignore=shutil.ignore_patterns(
                "Cache", "Code Cache", "GPUCache", "Service Worker", "Crashpad"))

    # 检测 cookie 文件
    cookie_file = os.path.join(default_profile, "Network", "Cookies")
    if os.path.exists(cookie_file):
        ck_size = os.path.getsize(cookie_file)
        log("ok", f"Cookie 文件存在: {ck_size} bytes")
    else:
        log("warn", "Cookie 文件不存在")

    # 打开浏览器检测登录
    opts = webdriver.ChromeOptions()
    opts.add_argument("--user-data-dir=" + pdir)
    opts.add_argument("--start-maximized")
    opts.add_experimental_option("detach", True)  # 不自动关闭

    driver = webdriver.Chrome(options=opts)
    driver.get(config.url)
    time.sleep(5)

    # 用 _check_login_state 检测
    needs_login = BaseHandler._check_login_state(driver, config)
    if needs_login:
        log("warn", f"检测结果: {R}需要登录{N}")
        log("info", "请在浏览器中手动完成登录...")
        log("info", "登录完成后按 Enter 继续")
        wait_for_user("等待手动登录...")

        # 再次检测
        time.sleep(3)
        needs_login = BaseHandler._check_login_state(driver, config)
        if needs_login:
            log("err", "仍未检测到登录状态")
        else:
            log("ok", f"{G}登录成功！{N}")
            # Cookie 已自动保存到 profile 目录
            if os.path.exists(cookie_file):
                log("ok", f"Cookie 已保存 ({os.path.getsize(cookie_file)} bytes)")
    else:
        log("ok", f"{G}已登录！{N}")

    # =========================================================
    # Step 3: 检测输入框 + 输入提示词
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 3/12: 检测输入框 + 输入提示词")
    print(f"{B}{'='*50}{N}")
    wait_for_user("观察浏览器输入框")

    from ai.handlers import create_handler
    handler = create_handler(config)

    # 找输入框
    try:
        el = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, config.prompt_selector)))
        if el.is_displayed() and el.is_enabled():
            log("ok", f"输入框找到: {config.prompt_selector}")
        else:
            log("warn", "输入框存在但不可用")
    except Exception as e:
        log("err", f"未找到输入框: {e}")
        driver.quit()
        return

    # 设置输入框引用
    handler._input_el = el
    # 输入
    log("info", "正在输入提示词...")
    success = handler.input_text(driver, prompt)
    if success:
        log("ok", f"提示词输入成功 ({len(prompt)} 字符)")
    else:
        log("err", "输入失败")
        driver.quit()
        return

    time.sleep(2)
    wait_for_user("观察输入框是否已填入文本")

    # =========================================================
    # Step 4: 提交
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 4/12: 提交")
    print(f"{B}{'='*50}{N}")
    wait_for_user("即将点击提交按钮")

    success = handler.submit(driver)
    if success:
        log("ok", "提交成功")
    else:
        # 即使 submit() 返回 False，按钮可能已经点了
        # submit() 内部只等了2秒检查回复，但AI需要更长时间
        # 不退出，继续尝试等待回复
        log("warn", "submit() 返回 False（但可能已点击提交，继续等待回复）")

    # =========================================================
    # Step 5: 等待回复 + 按钮状态检测
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 5/12: 等待回复 + 按钮状态检测")
    print(f"{B}{'='*50}{N}")
    log("info", "正在等待 AI 生成回复...")
    log("info", "观察浏览器中按钮状态变化")

    # 使用 handler.get_response（DeepSeekHandler 有独立实现）
    text = handler.get_response(driver, timeout=90)

    if text:
        log("ok", f"{G}回复获取成功！({len(text)} 字符){N}")
        log("info", f"回复前100字: {text[:100]}")
    else:
        log("err", "未获取到回复")
        driver.quit()
        return

    wait_for_user("观察回复内容是否完整")

    # =========================================================
    # Step 6: 数据清洗
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 6/12: 数据清洗（提取 JSON）")
    print(f"{B}{'='*50}{N}")

    from ai.decision_maker import parse_json_from_response, extract_suggestion_from_text

    # 尝试解析 JSON
    parsed = parse_json_from_response(text)
    if parsed and "candidates" in parsed:
        c = parsed["candidates"][0]
        log("ok", f"JSON 解析成功!")
        log("info", f"  评分: {c.get('overall_score', 0)}")
        log("info", f"  建议: {c.get('suggestion', 'N/A')}")
        log("info", f"  理由: {(c.get('reason', '') or '')[:80]}...")
        log("info", f"  风险: {(c.get('risk', '') or '')[:80]}")
    else:
        log("warn", "JSON 解析失败，使用原始文本")
        # 用文本提取建议
        sug = extract_suggestion_from_text(text)
        log("info", f"  文本提取建议: {sug}")

    wait_for_user()

    # =========================================================
    # Step 7: 保存到数据库
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 7/12: 保存到数据库")
    print(f"{B}{'='*50}{N}")

    from core.database import save_platform_result

    ov = c.get("overall_score", 0) if parsed else 0
    fs = c.get("fundamental_score", 0) if parsed else 0
    ts = c.get("technical_score", 0) if parsed else 0
    ss = c.get("sentiment_score", 0) if parsed else 0
    risk = c.get("risk", "") if parsed else ""
    clean_reason = c.get("reason", "").strip() if parsed else text
    suggestion = c.get("suggestion", "") if parsed else extract_suggestion_from_text(text)

    cleaned_json = json.dumps(parsed, ensure_ascii=False, indent=2) if parsed else ""
    save_raw = cleaned_json if cleaned_json else text

    save_platform_result(code, stock.get("stock_name", ""), date, platform,
                         suggestion, ov, fs, ts, ss,
                         clean_reason, risk, save_raw, "done")
    log("ok", f"已保存到数据库: {code}/{platform}")

    # =========================================================
    # Step 8: 二次验证
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 8/12: 二次验证 DB 写入")
    print(f"{B}{'='*50}{N}")

    time.sleep(2)
    from core.database import get_stock_analysis
    verify = get_stock_analysis(code, date)
    if verify:
        plat_list = [p for p in verify.get("platforms", []) if p["name"] == platform]
        if plat_list:
            p = plat_list[0]
            d = p.get("detail", {})
            log("ok", f"DB 验证通过")
            log("info", f"  建议: {p.get('suggestion')}")
            log("info", f"  评分: {d.get('overall_score', 0)}")
            log("info", f"  理由长度: {len(p.get('reason', ''))} 字")
            # 检查是否存了纯净 JSON
            if p.get("reason", "").strip().startswith("{"):
                log("warn", "⚠️ reason 字段仍为 JSON 格式，未清洗")
            else:
                log("ok", "✅ reason 已清洗为纯文本")
        else:
            log("err", f"未找到 {platform} 记录")
    else:
        log("err", "DB 回读为空")

    # =========================================================
    # Step 9: 聚合决策（从DB读取）
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 9/12: 聚合决策（从DB读取所有平台）")
    print(f"{B}{'='*50}{N}")

    from ai.decision_maker import AiOpinion, aggregate
    from core.database import save_aggregated_result

    full_data = get_stock_analysis(code, date)
    opinions = []
    if full_data and full_data.get("platforms"):
        for p in full_data.get("platforms", []):
            d = p.get("detail", {})
            opinions.append(AiOpinion(
                platform=p["name"], stock_code=code,
                suggestion=p.get("suggestion", "中性"),
                score=d.get("overall_score", 0),
                reason=p.get("reason", ""),
            ))
            log("info", f"  平台 {p['name']}: {p.get('suggestion')} ({d.get('overall_score', 0)})")

    if len(opinions) >= 1:
        decision = aggregate(opinions, method="weighted")
        log("ok", f"聚合完成!")
        log("info", f"  最终建议: {decision.final_suggestion}")
        log("info", f"  置信度: {decision.confidence}")
        log("info", f"  均分: {decision.avg_score}")
        log("info", f"  推荐数: {decision.positive_count}/{decision.total_count}")
    else:
        log("warn", "聚合数据不足")

    # =========================================================
    # Step 10: 保存聚合结果
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 10/12: 保存聚合结果到DB")
    print(f"{B}{'='*50}{N}")

    if len(opinions) >= 1:
        sn = stock.get("stock_name", "")
        save_aggregated_result(code, sn, date,
                               decision.final_suggestion, decision.confidence,
                               decision.avg_score, decision.positive_count,
                               decision.total_count, decision.method_used)
        log("ok", f"聚合结果已保存到 aggregated_analysis 表")
        time.sleep(1)
        verify_agg = get_stock_analysis(code, date)
        if verify_agg and verify_agg.get("aggregated", {}).get("final_suggestion"):
            agg2 = verify_agg["aggregated"]
            log("ok", f"聚合DB验证: {agg2.get('final_suggestion')} ({agg2.get('confidence')})")
        else:
            log("err", "聚合DB验证失败")
    else:
        log("warn", "无聚合数据可保存")

    # =========================================================
    # Step 11: 返回前端格式
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 11/12: 返回前端格式")
    print(f"{B}{'='*50}{N}")

    final = get_stock_analysis(code, date)
    if final:
        log("ok", f"状态: {final.get('status')}")
        log("info", f"平台数: {len(final.get('platforms', []))}")
        agg3 = final.get("aggregated", {})
        log("info", f"聚合建议: {agg3.get('final_suggestion', 'N/A')} 置信度={agg3.get('confidence', 'N/A')}")
        import json as _json
        preview = _json.dumps(final, ensure_ascii=False, indent=2)
        log("info", f"返回JSON长度: {len(preview)} 字符")
        print(f"\n  {Y}前端返回数据预览:{N}")
        print(f"  {preview[:500]}...")
    else:
        log("err", "最终数据读取失败")

    # =========================================================
    # 完成
    # =========================================================
    print(f"\n{G}{'='*50}{N}")
    log("step", f"{G}完整流程测试完成！{N}")
    print(f"{G}{'='*50}{N}")
    log("ok", f"平台: {pname}")
    log("ok", f"股票: {code}")
    log("ok", f"建议: {suggestion}")
    log("ok", f"评分: {ov}")
    log("ok", f"理由: {clean_reason[:60]}...")

    # 不关闭浏览器，让用户查看
    log("info", "浏览器保持打开，可查看结果。手动关闭即可。")

    # 关闭 driver（如果 detach 则浏览器保持打开）
    try:
        driver.quit()
    except:
        pass


if __name__ == "__main__":
    try:
        run_flow()
    except KeyboardInterrupt:
        print(f"\n{Y}测试已中断{N}")
    except Exception as e:
        print(f"\n{R}错误: {e}{N}")
        import traceback
        traceback.print_exc()
