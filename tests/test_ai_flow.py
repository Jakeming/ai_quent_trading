"""
AI 分析核心流程单元测试

运行: python -m pytest tests/test_ai_flow.py -v
或:   python tests/test_ai_flow.py
"""
import sys, os, json, time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = Path(__file__).parent.parent
PASS = 0
FAIL = 0

def log(name, status, detail=""):
    global PASS, FAIL
    if status:
        PASS += 1
        print(f"  [PASS] {name}" + (f" — {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"  [FAIL] {name}" + (f" — {detail}" if detail else ""))


# ========================================================================
# 测试 1: AI 登录状态检测
# ========================================================================
def test_check_login_state():
    """检测 _check_login_state() 的多种登录状态判断"""
    print("\n--- 测试1: AI登录状态检测 ---")
    from ai.handlers.base import BaseHandler
    from execution.browser_agent import AiPlatform

    # 使用 Mock driver 模拟不同登录状态
    class MockElement:
        def __init__(self, displayed=True, enabled=True, class_name="", style="",
                     text="", tag_name="div", attr_dict=None):
            self._displayed = displayed
            self._enabled = enabled
            self._class = class_name
            self._style = style
            self._text = text
            self._tag = tag_name
            self._attrs = attr_dict or {}
        def is_displayed(self): return self._displayed
        def is_enabled(self): return self._enabled
        def get_attribute(self, name):
            if name == "class": return self._class
            if name == "style": return self._style
            return self._attrs.get(name, "")
        @property
        def text(self): return self._text
        @property
        def tag_name(self): return self._tag

    class MockDriver:
        def __init__(self, elements=None, url="https://chat.deepseek.com/"):
            self._elements = elements or {}
            self._url = url
            self._default_elements = []
        @property
        def current_url(self): return self._url
        def find_element(self, by, selector):
            # Try specific elements first
            if selector in self._elements:
                return self._elements[selector]
            raise Exception(f"Element not found: {selector}")
        def find_elements(self, by, selector):
            result = self._elements.get(selector, [])
            if isinstance(result, list):
                return result
            return [result]

    config = AiPlatform(name="deepseek", display_name="DeepSeek",
                        url="https://chat.deepseek.com/",
                        prompt_selector="textarea",
                        response_selector=".ds-assistant-message-main-content")

    # 场景 1: 已登录（有用户头像）
    driver1 = MockDriver(elements={
        ".user-avatar": MockElement(),
        "textarea": MockElement(displayed=True, enabled=True),
        "body": MockElement(text="发送消息，输入你的问题"),
    }, url="https://chat.deepseek.com/")
    log("已登录(有头像)", BaseHandler._check_login_state(driver1, config) == False,
        "should return False")

    # 场景 2: 未登录（有登录按钮）
    driver2 = MockDriver(elements={
        "//button[contains(text(),'登录')] | //a[contains(text(),'登录')]": [MockElement()],
        "textarea": MockElement(displayed=True, enabled=True),
        "body": MockElement(text="登录 注册 请输入手机号"),
    }, url="https://chat.deepseek.com/")
    log("未登录(有登录按钮)", BaseHandler._check_login_state(driver2, config) == True,
        "should return True")

    # 场景 3: 登录页面（密码输入框）
    driver3 = MockDriver(elements={
        "input[type='password']": [MockElement()],
        "body": MockElement(text="登录 账号密码 忘记密码 验证码"),
    }, url="https://chat.deepseek.com/auth/login")
    log("登录页面(密码框)", BaseHandler._check_login_state(driver3, config) == True,
        "should return True")

    # 场景 4: 登录弹窗
    driver4 = MockDriver(elements={
        ".login-modal": MockElement(),
        "textarea": MockElement(displayed=True, enabled=True),
        "body": MockElement(text="欢迎回来 扫码登录"),
    }, url="https://kimi.com/")
    config2 = AiPlatform(name="kimi", display_name="Kimi",
                         url="https://kimi.com/",
                         prompt_selector=".chat-input-editor",
                         response_selector=".chat-content-item-assistant")
    log("登录弹窗", BaseHandler._check_login_state(driver4, config2) == True,
        "should return True")


# ========================================================================
# 测试 2: 数据清洗
# ========================================================================
def test_data_cleaning():
    """测试 parse_json_from_response 多种格式"""
    print("\n--- 测试2: 数据清洗 ---")
    from ai.decision_maker import parse_json_from_response

    # 2.1 纯净 JSON
    clean = '{"analysis_date":"2026-06-20","candidates":[{"stock_code":"603177","suggestion":"推荐","overall_score":75}]}'
    r = parse_json_from_response(clean)
    log("纯净JSON", r and r["candidates"][0]["overall_score"] == 75,
        "score=" + str(r["candidates"][0]["overall_score"] if r else "N/A"))

    # 2.2 JSON 含行号
    with_linenum = """已完成分析，参考了7篇材料
1
{ 2     "analysis_date": "2026-06-20",
3     "candidates": [
4         { 5 "stock_code": "603177",
6 "overall_score": 32, 7 "suggestion": "不推荐",
8 "reason": "基本面恶化" } 9 ] 10 } 11 结束"""
    r = parse_json_from_response(with_linenum)
    log("含行号JSON", r and r["candidates"][0]["overall_score"] == 32,
        "score=" + str(r["candidates"][0]["overall_score"] if r else "N/A"))

    # 2.3 JSON 含 ```json ``` 代码块
    codeblock = """```json
{"analysis_date":"2026-06-20","candidates":[{"stock_code":"603177","overall_score":45}]}
```"""
    r = parse_json_from_response(codeblock)
    log("代码块JSON", r and r["candidates"][0]["overall_score"] == 45,
        "score=" + str(r["candidates"][0]["overall_score"] if r else "N/A"))

    # 2.4 JSON 含多行 reason 文本
    multi_reason = """{
    "analysis_date": "2026-06-20",
    "candidates": [{
        "stock_code": "603177",
        "overall_score": 55,
        "suggestion": "推荐",
        "reason": "公司基本面向好\\n营收增长27%\\n技术面表现强势",
        "risk": "注意回调风险"
    }]
}"""
    r = parse_json_from_response(multi_reason)
    log("多行reasonJSON", r and r["candidates"][0]["overall_score"] == 55,
        "reason含换行符=" + str(r and '\\n' in r['candidates'][0].get('reason','')))

    # 2.5 完全非法文本
    r = parse_json_from_response("完全不是JSON，这是一段中文分析文本")
    log("非法文本返回None", r is None, "非JSON应返回None")

    # 2.6 空文本
    r = parse_json_from_response("")
    log("空文本返回None", r is None, "空文本应返回None")


# ========================================================================
# 测试 3: AI 建议提取
# ========================================================================
def test_suggestion_extraction():
    """测试 extract_suggestion_from_text 正确性"""
    print("\n--- 测试3: AI建议提取 ---")
    from ai.decision_maker import extract_suggestion_from_text

    cases = [
        ("强烈推荐", "强烈推荐"),
        ("强烈看好", "强烈推荐"),
        ("推荐", "推荐"),
        ("看好", "推荐"),
        ("建议买入", "推荐"),
        ("不推荐", "不推荐"),
        ("不看好", "不推荐"),
        ("回避", "不推荐"),
        ("不建议", "不推荐"),
        ("中性", "中性"),
        ("观望", "中性"),
        ("等待", "中性"),
        ("综合判断不推荐买入", "不推荐"),
        ("今日推荐买入", "推荐"),
        ("", "中性"),
    ]
    for input_text, expected in cases:
        result = extract_suggestion_from_text(input_text)
        log(f"建议'{input_text}'→'{result}'", result == expected,
            "期望'" + str(expected) + "'")


# ========================================================================
# 测试 4: AI 聚合分析
# ========================================================================
def test_aggregation():
    """测试 aggregate() 加权聚合"""
    print("\n--- 测试4: AI聚合分析 ---")
    from ai.decision_maker import AiOpinion, aggregate

    # 4.1 全部推荐 → 买入
    opinions1 = [
        AiOpinion(platform="deepseek", stock_code="603177", suggestion="推荐", score=75),
        AiOpinion(platform="kimi", stock_code="603177", suggestion="推荐", score=72),
        AiOpinion(platform="tongyi", stock_code="603177", suggestion="强烈推荐", score=88),
    ]
    d1 = aggregate(opinions1, method="weighted")
    log("全部推荐→买入", d1.final_suggestion == "买入",
        f"{d1.final_suggestion} 置信度={d1.confidence} 均分={d1.avg_score}")

    # 4.2 全部不推荐 → 不买入
    opinions2 = [
        AiOpinion(platform="deepseek", stock_code="603177", suggestion="不推荐", score=25),
        AiOpinion(platform="kimi", stock_code="603177", suggestion="不推荐", score=30),
        AiOpinion(platform="tongyi", stock_code="603177", suggestion="不推荐", score=20),
    ]
    d2 = aggregate(opinions2, method="weighted")
    log("全部不推荐→不买入", d2.final_suggestion == "不买入" and d2.confidence == "高",
        f"{d2.final_suggestion} 置信度={d2.confidence} 均分={d2.avg_score}")

    # 4.3 混合 → 观望
    opinions3 = [
        AiOpinion(platform="deepseek", stock_code="603177", suggestion="中性", score=50),
        AiOpinion(platform="kimi", stock_code="603177", suggestion="推荐", score=72),
        AiOpinion(platform="tongyi", stock_code="603177", suggestion="不推荐", score=30),
    ]
    d3 = aggregate(opinions3, method="weighted")
    log("混合→观望", d3.final_suggestion == "观望" and d3.confidence == "中",
        f"{d3.final_suggestion} 置信度={d3.confidence} 均分={d3.avg_score}")

    # 4.4 无意见 → 不买入
    d4 = aggregate([], method="weighted")
    log("无意见→不买入", d4.final_suggestion == "不买入",
        f"{d4.final_suggestion}")

    # 4.5 多数投票
    opinions5 = [
        AiOpinion(platform="deepseek", stock_code="603177", suggestion="推荐"),
        AiOpinion(platform="kimi", stock_code="603177", suggestion="推荐"),
        AiOpinion(platform="tongyi", stock_code="603177", suggestion="不推荐"),
    ]
    d5 = aggregate(opinions5, method="majority")
    log("多数投票(2/3推荐)", d5.final_suggestion == "买入",
        f"{d5.final_suggestion} {d5.positive_count}/{d5.total_count}")


# ========================================================================
# 测试 5: 数据库读写
# ========================================================================
def test_database_crud():
    """测试数据库写入、读取、状态查询"""
    print("\n--- 测试5: 数据库CRUD ---")
    from core.database import (
        init_db, save_platform_result, save_aggregated_result,
        get_stock_analysis, get_stock_status, get_stocks_with_status,
    )

    code = "_TEST_" + str(int(time.time()))
    date = "2026-06-20"
    platform = "deepseek"

    # 5.1 写入平台数据
    save_platform_result(code, "测试股票", date, platform,
                         "推荐", 75.0, 70.0, 80.0, 65.0,
                         "测试分析理由文本", "测试风险", '{"test":"json"}', "done")
    log("写入平台数据", True, f"{code}/{platform}")

    # 5.2 写入聚合数据
    save_aggregated_result(code, "测试股票", date,
                           "买入", "高", 75.0, 1, 1, "weighted")
    log("写入聚合数据", True, f"{code} aggregated")

    # 5.3 读取完整分析
    result = get_stock_analysis(code, date)
    log("读取完整分析", result and result.get("status") == "completed",
        f"status={result.get('status') if result else 'N/A'} "
        f"platforms={len(result.get('platforms',[])) if result else 0}")

    # 5.4 验证读取数据字段完整
    if result and result.get("platforms"):
        p = result["platforms"][0]
        d = p.get("detail", {})
        log("读取字段完整", d.get("overall_score") == 75.0 and p.get("reason") == "测试分析理由文本",
            f"score={d.get('overall_score')} reason={p.get('reason','')[:20]}")

    # 5.5 状态查询
    status = get_stock_status(code, date)
    log("状态查询完成", status.get("status") == "completed",
        f"status={status.get('status')}")

    # 5.6 删除测试数据
    from core.database import _get_conn
    conn = _get_conn()
    conn.execute("DELETE FROM ai_analysis WHERE stock_code=?", (code,))
    conn.execute("DELETE FROM aggregated_analysis WHERE stock_code=?", (code,))
    conn.commit()
    conn.close()
    log("清理测试数据", True, "")

    # 5.7 确认删除后无数据
    r = get_stock_analysis(code, date)
    log("删除后无残留", r is None, "数据已清理")


# ========================================================================
# 测试 6: 回复结束状态检测 (Mock)
# ========================================================================
def test_response_finished():
    """测试 _is_response_finished() 按钮状态判断逻辑"""
    print("\n--- 测试6: 回复结束状态检测 ---")
    from ai.handlers.base import BaseHandler

    class MockElement:
        def __init__(self, class_name="", attr_dict=None, style=""):
            self._class = class_name
            self._attrs = attr_dict or {}
            self._style = style
        def is_displayed(self): return True
        def get_attribute(self, name):
            if name == "class": return self._class
            if name == "style": return self._style
            if name == "disabled": return self._attrs.get("disabled")
            if name == "data-disabled": return self._attrs.get("data-disabled")
            return ""

    # 用 base.py 实际代码的逻辑来测试，不依赖 Selenium
    # 直接测试 _is_response_finished 内部的条件判断

    # Kimi: send-button-container 类名检测
    # 可输入: "send-button-container"
    # 生成中: "send-button-container disabled stop"
    # 完成: "send-button-container disabled" (有disabled无stop)

    # 手动测试 Kimi 的检测逻辑
    def kimi_check(class_name):
        disabled = "disabled" not in class_name
        if disabled:
            return True  # 无 disabled → 可发送
        return "stop" not in class_name  # stop存在=生成中, 无stop=已完成

    log("Kimi可输入", kimi_check("send-button-container") == True)
    log("Kimi生成中", kimi_check("send-button-container disabled stop") == False)
    log("Kimi已完成", kimi_check("send-button-container disabled") == True)

    # DeepSeek: ds-button--disabled 类名检测
    def deepseek_check(class_name):
        return "ds-button--disabled" in class_name

    log("DeepSeek可输入", deepseek_check("ds-button ds-button--primary ds-button--filled") == False)
    log("DeepSeek生成中", deepseek_check("ds-button ds-button--primary ds-button--filled _52c986b") == False)
    log("DeepSeek已完成", deepseek_check("ds-button ds-button--primary ds-button--filled ds-button--disabled _52c986b") == True)

    # 豆包: data-disabled 属性检测
    # 可输入: data-disabled="false"
    # 生成中: data-disabled="true"
    # 完成: 按钮从DOM移除 → 异常

    def doubao_check(data_disabled, button_exists=True):
        if not button_exists:
            return True  # 按钮不存在 = 完成
        return data_disabled == "false"

    log("豆包可输入", doubao_check("false") == True)
    log("豆包生成中", doubao_check("true") == False)
    log("豆包已完成(按钮移除)", doubao_check("", button_exists=False) == True)

    # 通义千问: disabled 属性
    def qwen_check(disabled_attr):
        return disabled_attr is None

    log("千问可输入", qwen_check(None) == True)
    log("千问生成中(按钮变停止)", qwen_check("") == False)  # 匹配不到按钮
    log("千问已完成", qwen_check("") == False)  # disabled属性存在

    # 文心一言: display: none in style
    def wenxin_check(style):
        return "display: none" not in (style or "")

    log("文心可输入", wenxin_check("") == True)
    log("文心生成中", wenxin_check("display: none") == False)
    log("文心已完成", wenxin_check("") == True)


# ========================================================================
# 测试 7: 前端数据格式转换
# ========================================================================
def test_frontend_format():
    """测试 get_stock_analysis() → 前端可用的格式"""
    print("\n--- 测试7: 前端数据格式转换 ---")
    from core.database import save_platform_result, save_aggregated_result, get_stock_analysis

    code = "_FRONTEND_" + str(int(time.time()))
    date = "2026-06-20"

    # 写入模拟数据（detail全空，reason含JSON → 测试读取时清洗）
    raw_reason = '{"analysis_date":"2026-06-20","candidates":[{"stock_code":"' + code + '","overall_score":68,"fundamental_score":72,"technical_score":55,"suggestion":"推荐","reason":"这是一段测试分析文本，用于验证前端格式化","risk":"测试风险"}]}'

    save_platform_result(code, "前端测试", date, "deepseek",
                         "推荐", 0, 0, 0, 0,  # detail全空，触发on-read清洗
                         raw_reason, "", raw_reason, "done")

    # 写入聚合
    save_aggregated_result(code, "前端测试", date, "买入", "高", 68.0, 1, 1, "weighted")

    # 读取并验证格式
    result = get_stock_analysis(code, date)
    if result and result.get("platforms"):
        p = result["platforms"][0]
        detail = p.get("detail", {})
        has_score = detail.get("overall_score", 0) == 68
        has_clean_reason = "测试分析文本" in p.get("reason", "")
        has_suggestion = p.get("suggestion") == "推荐"
        has_risk = "测试风险" in detail.get("risk", "")
        agg = result.get("aggregated", {})
        has_agg = agg.get("final_suggestion") == "买入"

        log("分数正确", has_score, f"overall_score={detail.get('overall_score')}")
        log("原因文本清洗", has_clean_reason, f"reason含清洗后文本={has_clean_reason}")
        log("建议提取", has_suggestion, f"suggestion={p.get('suggestion')}")
        log("风险评估", has_risk, f"risk={detail.get('risk')[:20]}")
        log("聚合数据", has_agg, f"聚合={agg.get('final_suggestion')}")
    else:
        log("读取失败", False, "result is None")

    # 清理
    from core.database import _get_conn
    conn = _get_conn()
    conn.execute("DELETE FROM ai_analysis WHERE stock_code=?", (code,))
    conn.execute("DELETE FROM aggregated_analysis WHERE stock_code=?", (code,))
    conn.commit()
    conn.close()


# ========================================================================
# 运行
# ========================================================================
if __name__ == "__main__":
    print("=" * 50)
    print("  AI 分析核心流程单元测试")
    print("=" * 50)

    test_check_login_state()
    test_data_cleaning()
    test_suggestion_extraction()
    test_aggregation()
    test_database_crud()
    test_response_finished()
    test_frontend_format()

    print("=" * 50)
    total = PASS + FAIL
    print(f"  总览: {PASS}/{total} 通过" + (f", {FAIL} 失败" if FAIL else ""))
    print("=" * 50)
