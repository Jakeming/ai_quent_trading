"""
浏览器智能体 — 自动化操作 AI 网站

通过 Selenium 控制浏览器，向多个 AI 平台并发提问：
- DeepSeek (chat.deepseek.com)
- Kimi (kimi.moonshot.cn)
- 通义千问 (tongyi.aliyun.com)
- 文心一言 (yiyan.baidu.com)
- 豆包 (doubao.com)

并行发送请求，收集回复文本。
"""
import sys
import os
import time
import json
import threading
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from datetime import datetime
from loguru import logger

from ai.decision_maker import (
    AiOpinion, AggregatedDecision, aggregate_by_stock,
    parse_json_from_response, extract_suggestion_from_text,
)


@dataclass
class AiPlatform:
    """AI 平台配置"""
    name: str                    # 唯一标识: deepseek / kimi / tongyi / yiyan / doubao
    display_name: str            # 中文名
    url: str                     # 首页 URL
    prompt_selector: str = ""    # 输入框 CSS 选择器（需实测）
    submit_selector: str = ""    # 提交按钮 CSS 选择器
    response_selector: str = ""  # 回复内容 CSS 选择器
    wait_seconds: float = 30.0   # 最长等待回复时间


# ==================== AI 平台配置 ====================

AI_PLATFORMS = [
    AiPlatform(
        name="deepseek", display_name="DeepSeek",
        url="https://chat.deepseek.com/",
        prompt_selector="textarea",
        submit_selector="button[type='submit']",
        response_selector=".ds-assistant-message-main-content",
        wait_seconds=30.0,
    ),
    AiPlatform(
        name="kimi", display_name="Kimi",
        url="https://kimi.com/",
        prompt_selector=".chat-input-editor",
        submit_selector=".send-icon, .iconify.send-icon",
        response_selector=".chat-content-item-assistant",
        wait_seconds=35.0,
    ),
    AiPlatform(
        name="tongyi", display_name="通义千问",
        url="https://www.qianwen.com/chat/",
        prompt_selector="textarea, [contenteditable='true']",
        submit_selector="#qwpcicon-sendChat, button[type='submit']",
        response_selector=".answer-common-card, .qk-md-paragraph",
        wait_seconds=40.0,
    ),
    AiPlatform(
        name="yiyan", display_name="文心一言",
        url="https://yiyan.baidu.com/",
        prompt_selector="textarea, [contenteditable='true']",
        submit_selector="button[type='submit'], .send-btn",
        response_selector=".agent-markdown, .mdRenderContainer__aCAHZRRB",
        wait_seconds=40.0,
    ),
    AiPlatform(
        name="doubao", display_name="豆包",
        url="https://www.doubao.com/chat/",
        prompt_selector="textarea, .semi-input-textarea",
        submit_selector="button[type='submit']",
        response_selector=".justify-start .whitespace-pre-wrap",
        wait_seconds=35.0,
    ),
]


class BrowserAgent:
    """浏览器智能体

    使用 Selenium 控制浏览器，管理多个 AI 网站的会话。

    用法：
        agent = BrowserAgent()
        results = agent.ask_all("分析600519茅台...")
        # results = { "deepseek": "回复文本", "kimi": "回复文本", ... }
    """

    def __init__(self, headless: bool = False, data_dir: str = None):
        """
        Args:
            headless: 是否无头模式
            data_dir: 浏览器用户数据目录（保持登录状态）
                      默认在项目根目录创建 .browser_data 目录
        """
        self.headless = headless
        self.data_dir = data_dir or self._default_data_dir()
        self._driver = None
        self._initialized = False
        self._sessions: Dict[str, dict] = {}  # platform → {"tab": handle, "ready": bool}

    @staticmethod
    def _default_data_dir() -> str:
        """默认用户数据目录"""
        import tempfile
        # 使用当前工作目录（项目根目录）
        cwd = os.getcwd()
        default = os.path.join(cwd, ".browser_data")
        os.makedirs(default, exist_ok=True)
        return default

    def init(self):
        """初始化浏览器驱动"""
        if self._initialized:
            return

        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
        except ImportError:
            logger.error("Selenium 未安装，请运行: pip install selenium webdriver-manager")
            raise

        options = Options()
        if self.headless:
            options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1280,800")

        # 用户数据目录（保持登录状态）
        if self.data_dir:
            options.add_argument(f"--user-data-dir={self.data_dir}")

        # Selenium 4.6+ 内置 Selenium Manager，自动管理 ChromeDriver
        self._driver = webdriver.Chrome(options=options)

        self._initialized = True
        logger.info("浏览器智能体初始化完成")

    def _ensure_init(self):
        if not self._initialized:
            self.init()

    def ask(self, platform: str, prompt: str) -> Optional[str]:
        """向指定 AI 平台提问

        Args:
            platform: AI 平台名称（deepseek / kimi / tongyi / yiyan / doubao）
            prompt: 提示词

        Returns:
            AI 回复文本，或 None（失败）
        """
        self._ensure_init()

        config = next((p for p in AI_PLATFORMS if p.name == platform), None)
        if not config:
            logger.error(f"未知 AI 平台: {platform}")
            return None

        logger.info(f"[{config.display_name}] 开始提问...")

        try:
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            from selenium.common.exceptions import TimeoutException

            driver = self._driver

            # 直接导航（不创建新标签页，避免 Chrome profile 兼容性问题）
            driver.get(config.url)

            # 等待页面加载
            time.sleep(3)

            # 检测是否在登录页面
            current_url = driver.current_url.lower()
            login_keywords = ["sign_in", "signin", "login", "log_in", "auth", "account"]
            if any(kw in current_url for kw in login_keywords):
                logger.warning(
                    f"[{config.display_name}] 检测到登录页面，请手动登录...\n"
                    f"  当前 URL: {current_url}\n"
                    f"  你有 90 秒时间完成登录，登录后脚本将自动继续..."
                )
                # 等待页面 URL 不再包含登录关键词
                WebDriverWait(driver, 90).until(
                    lambda d: not any(kw in d.current_url.lower() for kw in login_keywords)
                )
                time.sleep(2)
                logger.success(f"[{config.display_name}] 登录成功")

            # 查找输入框前，先检测登录弹窗或登录页面文本
            login_modal_selectors = [".login-modal-mask", ".login-modal", "[class*='login']", "[class*='auth']"]
            has_login_modal = False
            for modal_sel in login_modal_selectors:
                try:
                    els = driver.find_elements(By.CSS_SELECTOR, modal_sel)
                    for el in els:
                        if el.is_displayed():
                            has_login_modal = True
                            break
                except:
                    pass

            # 也检查页面文本中是否有登录关键字
            if not has_login_modal:
                try:
                    body_text = driver.find_element(By.TAG_NAME, "body").text[:2000].lower()
                    login_words = ["扫码登录", "账号登录", "发送验证码", "手机号登录", "sign in", "log in"]
                    if any(kw in body_text for kw in login_words):
                        has_login_modal = True
                except:
                    pass

            if has_login_modal:
                logger.warning(
                    f"[{config.display_name}] 检测到登录弹窗，请手动登录...\n"
                    f"  你有 90 秒时间完成登录，登录后脚本将自动继续..."
                )
                # 等待登录弹窗消失
                login_detected = True
                for _ in range(90):
                    time.sleep(1)
                    login_detected = False
                    for modal_sel in login_modal_selectors:
                        try:
                            els = driver.find_elements(By.CSS_SELECTOR, modal_sel)
                            for el in els:
                                if el.is_displayed():
                                    login_detected = True
                                    break
                        except:
                            pass
                    if not login_detected:
                        logger.success(f"[{config.display_name}] 登录成功")
                        break
                if login_detected:
                    logger.error(f"[{config.display_name}] 登录超时")
                    return None

            # 查找输入框（如果没登录弹窗，等待最多 15 秒）
            # 如果找不到，可能是弹窗登录（URL 不变），等 90 秒用户手动登录
            try:
                input_box = WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, config.prompt_selector))
                )
            except:
                logger.warning(
                    f"[{config.display_name}] 未找到输入框，可能是弹窗登录...\n"
                    f"  你有 90 秒时间手动登录，登录后脚本将自动继续..."
                )
                try:
                    WebDriverWait(driver, 90).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, config.prompt_selector))
                    )
                    logger.success(f"[{config.display_name}] 登录成功")
                except:
                    logger.error(f"[{config.display_name}] 登录超时或选择器不匹配")
                    return None

            input_box = driver.find_element(By.CSS_SELECTOR, config.prompt_selector)
            input_box.clear()

            # 使用剪贴板粘贴输入长文本（比 send_keys 更稳定，避免长文本触发提交）
            paste_success = False
            try:
                import pyperclip
                pyperclip.copy(prompt)
                input_box.click()
                time.sleep(0.3)
                from selenium.webdriver.common.keys import Keys
                input_box.send_keys(Keys.CONTROL, 'v')
                paste_success = True
                logger.info(f"[{config.display_name}] 通过剪贴板粘贴提示词 ({len(prompt)} 字符)")
            except:
                pass

            if not paste_success:
                # 降级：JS 方式设置输入框（保留换行）
                tag_name = input_box.tag_name.lower()
                if tag_name == "textarea" or tag_name == "input":
                    driver.execute_script(
                        "arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('input', {bubbles: true}));",
                        input_box, prompt
                    )
                else:
                    driver.execute_script(
                        "arguments[0].textContent = arguments[1]; arguments[0].dispatchEvent(new Event('input', {bubbles: true}));",
                        input_box, prompt
                    )
            time.sleep(1)

            # 点击提交按钮（支持多种选择器，自动尝试第一个匹配的）
            from selenium.webdriver.support.ui import WebDriverWait as Wait
            from selenium.webdriver.support import expected_conditions as EC
            from selenium.common.exceptions import TimeoutException, NoSuchElementException

            submit_selectors = [s.strip() for s in config.submit_selector.split(",")]
            submit_clicked = False
            for sel in submit_selectors:
                try:
                    btn = Wait(driver, 3).until(EC.element_to_be_clickable((By.CSS_SELECTOR, sel)))
                    btn.click()
                    submit_clicked = True
                    break
                except (TimeoutException, NoSuchElementException):
                    continue

            if not submit_clicked:
                logger.warning(f"[{config.display_name}] 未找到提交按钮，尝试 Enter 键...")
                try:
                    from selenium.webdriver.common.keys import Keys
                    input_box.send_keys(Keys.RETURN)
                    submit_clicked = True
                except:
                    logger.error(f"[{config.display_name}] 无法提交")
                    return None

            # 等待回复出现（轮询等待文本稳定，确保完整生成）
            skip_keywords = ["正在思考", "思考中", "thinking", "生成中", "writing"]
            try:
                # 第一步：等待至少一个回复元素出现
                response_elem = WebDriverWait(driver, config.wait_seconds).until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, config.response_selector)
                    )
                )

                # 第二步：轮询等待文本稳定（每 2 秒检查一次，最多 60 秒）
                last_text = ""
                stable_count = 0
                max_stable_polls = 8  # 连续 8 次文本不变（~16 秒）视为稳定
                for _ in range(30):  # 最多轮询 60 秒
                    time.sleep(2)
                    elements = driver.find_elements(By.CSS_SELECTOR, config.response_selector)
                    current_text = "\n".join([el.text for el in elements])

                    # 检查是否是中间状态
                    if any(kw in current_text.lower() for kw in skip_keywords):
                        logger.info(f"[{config.display_name}] 正在生成中...")
                        last_text = current_text
                        continue

                    if current_text == last_text and len(current_text.strip()) > 0:
                        stable_count += 1
                        if stable_count >= max_stable_polls:
                            full_text = current_text
                            logger.success(
                                f"[{config.display_name}] 回复获取成功 "
                                f"({len(full_text)} 字符)"
                            )
                            return full_text
                    else:
                        stable_count = 0
                    last_text = current_text

                # 超时后使用最后获取的文本
                full_text = last_text
                if full_text.strip():
                    logger.warning(f"[{config.display_name}] 回复可能未完全生成")
                    return full_text
                return None

            except TimeoutException:
                logger.warning(f"[{config.display_name}] 回复超时")
                return None

        except Exception as e:
            logger.error(f"[{config.display_name}] 提问失败: {e}")
            return None

        finally:
            pass  # 不再关闭标签页，保持浏览器打开

    def ask_all(self, prompt: str, platforms: List[str] = None,
                timeout: float = 60.0) -> Dict[str, Optional[str]]:
        """向多个 AI 平台并行提问

        使用线程池并发发送请求，等待所有完成。

        Args:
            prompt: 提示词
            platforms: 平台列表（默认全部）
            timeout: 总超时时间（秒）

        Returns:
            { platform_name: response_text }
        """
        if platforms is None:
            platforms = [p.name for p in AI_PLATFORMS]

        results = {}
        threads = []
        lock = threading.Lock()

        def ask_thread(p_name: str):
            response = self.ask(p_name, prompt)
            with lock:
                results[p_name] = response

        for p_name in platforms:
            t = threading.Thread(target=ask_thread, args=(p_name,), daemon=True)
            threads.append(t)
            t.start()

        # 等待所有完成
        for t in threads:
            t.join(timeout=timeout)

        return results

    def ask_for_screening(
        self,
        prompt: str,
        platforms: List[str] = None,
    ) -> Dict[str, AiOpinion]:
        """筛选场景：向多 AI 提问并解析为结构化意见

        Args:
            prompt: 提示词（如 after_close_prompt）
            platforms: AI 平台列表

        Returns:
            { platform: AiOpinion }
        """
        raw_results = self.ask_all(prompt, platforms)

        opinions = {}
        for platform, text in raw_results.items():
            if not text:
                opinions[platform] = AiOpinion(
                    platform=platform, stock_code="",
                    suggestion="中性", reason="未获取到回复",
                )
                continue

            # 尝试解析 JSON
            parsed = parse_json_from_response(text)
            if parsed and "candidates" in parsed:
                # 多只股票的情况
                for c in parsed["candidates"]:
                    op = AiOpinion(
                        platform=platform,
                        stock_code=c.get("stock_code", ""),
                        suggestion=c.get("suggestion", "中性"),
                        score=c.get("overall_score", 50),
                        reason=c.get("reason", ""),
                        raw_response=text,
                    )
                    opinions[platform] = op
                    break  # 取第一只股票
            elif parsed and "final_suggestion" in parsed:
                # 元裁决的情况
                opinions[platform] = AiOpinion(
                    platform=platform,
                    stock_code="",
                    suggestion=parsed["final_suggestion"],
                    reason=parsed.get("reason", ""),
                    raw_response=text,
                )
            else:
                # 自由文本，提取关键词
                opinions[platform] = AiOpinion(
                    platform=platform,
                    stock_code="",
                    suggestion=extract_suggestion_from_text(text),
                    reason=text[:200],
                    raw_response=text,
                )

        return opinions

    def close(self):
        """关闭浏览器"""
        if self._driver:
            try:
                self._driver.quit()
            except:
                pass
            self._driver = None
            self._initialized = False
            logger.info("浏览器智能体已关闭")

    def __enter__(self):
        self.init()
        return self

    def __exit__(self, *args):
        self.close()


# ==================== 便捷函数 ====================

def run_ai_screening(
    candidates: List[Dict],
    prompt_template: str,
    platforms: List[str] = None,
    aggregate_method: str = "weighted",
    headless: bool = False,
) -> Dict:
    """完整 AI 筛选流程

    1. 生成提示词
    2. 向多 AI 并行提问
    3. 解析回复为结构化意见
    4. 聚合为最终决策

    Args:
        candidates: 候选股列表
        prompt_template: 提示词模板函数（接收 candidates 参数）
        platforms: AI 平台列表
        aggregate_method: 聚合方法
        headless: 是否无头模式

    Returns:
        {
            "opinions": { platform: AiOpinion },
            "decisions": { stock_code: AggregatedDecision },
            "raw_responses": { platform: text },
        }
    """
    from ai.prompt_templates import after_close_prompt

    prompt = prompt_template(candidates) if callable(prompt_template) else prompt_template

    with BrowserAgent(headless=headless) as agent:
        raw = agent.ask_all(prompt, platforms)

    # 解析为结构化意见
    opinions = []
    for platform, text in raw.items():
        if not text:
            continue
        parsed = parse_json_from_response(text)
        if parsed and "candidates" in parsed:
            for c in parsed["candidates"]:
                opinions.append(AiOpinion(
                    platform=platform,
                    stock_code=c.get("stock_code", ""),
                    suggestion=c.get("suggestion", "中性"),
                    score=c.get("overall_score", 50),
                    reason=c.get("reason", ""),
                    raw_response=text,
                ))

    # 按股票聚合
    decisions = aggregate_by_stock(opinions, method=aggregate_method)

    # 返回推荐买入的股票代码
    approved = [
        code for code, dec in decisions.items()
        if dec.final_suggestion == "买入"
    ]

    return {
        "opinions": opinions,        "decisions": decisions,
        "approved": approved,
        "raw_responses": raw,
    }


def run_ai_screening(
    candidates: List[Dict],
    prompt_template: str,
    platforms: List[str] = None,
    aggregate_method: str = "weighted",
    headless: bool = False,
) -> Dict:
    """完整 AI 筛选流程

    1. 生成提示词
    2. 向多 AI 并行提问
    3. 解析回复为结构化意见
    4. 聚合为最终决策

    Args:
        candidates: 候选股列表
        prompt_template: 提示词模板函数（接收 candidates 参数）
        platforms: AI 平台列表
        aggregate_method: 聚合方法
        headless: 是否无头模式

    Returns:
        {
            "opinions": { platform: AiOpinion },
            "decisions": { stock_code: AggregatedDecision },
            "raw_responses": { platform: text },
        }
    """
    from ai.prompt_templates import after_close_prompt

    prompt = prompt_template(candidates) if callable(prompt_template) else prompt_template

    with BrowserAgent(headless=headless) as agent:
        raw = agent.ask_all(prompt, platforms)

    # 解析为结构化意见
    opinions = []
    for platform, text in raw.items():
        if not text:
            continue
        parsed = parse_json_from_response(text)
        if parsed and "candidates" in parsed:
            for c in parsed["candidates"]:
                opinions.append(AiOpinion(
                    platform=platform,
                    stock_code=c.get("stock_code", ""),
                    suggestion=c.get("suggestion", "中性"),
                    score=c.get("overall_score", 50),
                    reason=c.get("reason", ""),
                    raw_response=text,
                ))

    # 按股票聚合
    decisions = aggregate_by_stock(opinions, method=aggregate_method)

    # 返回推荐买入的股票代码
    approved = [
        code for code, dec in decisions.items()
        if dec.final_suggestion == "买入"
    ]

    return {
        "opinions": opinions,
        "decisions": decisions,
        "approved": approved,
        "raw_responses": raw,
    }
