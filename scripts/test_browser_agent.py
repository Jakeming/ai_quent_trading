"""
BrowserAgent AI 平台选择器实测脚本

逐个测试 5 个 AI 平台的选择器是否有效。
非无头模式运行，方便观察浏览器操作。

运行：python scripts/test_browser_agent.py
"""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from execution.browser_agent import BrowserAgent, AI_PLATFORMS
from loguru import logger
import time

# 测试用的简单提示词
TEST_PROMPT = '你好，请回复"好的"即可，不要输出其他内容。只需回复：好的'


def test_platform(platform_name: str) -> bool:
    """测试单个 AI 平台的选择器

    流程：
    1. 打开平台 URL
    2. 找到输入框，输入提示词
    3. 点击提交按钮
    4. 等待回复出现
    5. 打印结果

    Args:
        platform_name: AI 平台名称

    Returns:
        True = 选择器有效，False = 需要调整
    """
    config = next((p for p in AI_PLATFORMS if p.name == platform_name), None)
    if not config:
        print(f"  [!] 未知平台: {platform_name}")
        return False

    print(f"\n{'='*60}")
    print(f"  测试: {config.display_name} ({config.url})")
    print(f"  输入框选择器: {config.prompt_selector}")
    print(f"  提交按钮选择器: {config.submit_selector}")
    print(f"  回复选择器: {config.response_selector}")
    print(f"  超时: {config.wait_seconds}s")
    print(f"{'='*60}")

    agent = BrowserAgent(headless=False)

    try:
        agent.init()
        driver = agent._driver
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.common.exceptions import TimeoutException, NoSuchElementException

        # 打开页面
        print(f"\n  [1/4] 正在打开 {config.display_name}...")
        driver.get(config.url)

        # 等待页面加载，最多 15 秒，检测是否跳转到登录页或需要弹窗登录
        login_keywords = ["sign_in", "signin", "login", "log_in", "auth", "account"]
        found_input = False
        for _ in range(15):
            time.sleep(1)
            current = driver.current_url.lower()
            if any(kw in current for kw in login_keywords):
                print(f"  [!] 检测到登录页面 ({current})")
                print(f"  你有 90 秒时间手动登录，登录后脚本自动继续...")
                try:
                    WebDriverWait(driver, 90).until(
                        lambda d: not any(kw in d.current_url.lower() for kw in login_keywords)
                    )
                    print(f"  [OK] 登录成功")
                except:
                    print(f"  [FAIL] 登录超时")
                    return False
                found_input = True
                break
            # 如果找到了输入框，还需要检查是否有登录弹窗（有些平台输入框可见但未登录）
            try:
                driver.find_element(By.CSS_SELECTOR, config.prompt_selector)
                # 检查是否有登录弹窗覆盖（如 Kimi 的 .login-modal-mask）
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

                # 也检查页面文本中是否有登录相关关键字
                page_text = driver.find_element(By.TAG_NAME, "body").text[:2000].lower()
                login_words = ["扫码登录", "账号登录", "发送验证码", "sign in", "log in", "手机号登录"]
                has_login_text = any(kw in page_text for kw in login_words)

                if has_login_modal or has_login_text:
                    print(f"  [!] 检测到登录状态（弹窗/登录页），你有 90 秒时间手动登录...")
                    # 等待登录弹窗消失或页面不再包含登录关键字
                    for _ in range(90):
                        time.sleep(1)
                        still_login = False
                        for modal_sel in login_modal_selectors:
                            try:
                                els = driver.find_elements(By.CSS_SELECTOR, modal_sel)
                                for el in els:
                                    if el.is_displayed():
                                        still_login = True
                                        break
                            except:
                                pass
                        if not still_login:
                            body_text = driver.find_element(By.TAG_NAME, "body").text[:2000].lower()
                            if not any(kw in body_text for kw in login_words):
                                print(f"  [OK] 登录成功")
                                break
                    else:
                        print(f"  [FAIL] 登录超时")
                        return False
                else:
                    print(f"  [OK] 已登录，输入框可见")
                found_input = True
                break
            except:
                pass

        # 如果 15 秒后仍未找到输入框且不在登录页 URL，可能是弹窗登录，等用户手动操作
        if not found_input:
            print(f"  [!] 未检测到输入框，等待手动登录（弹窗登录）...")
            print(f"  你有 90 秒时间完成登录，登录后脚本自动继续...")
            try:
                WebDriverWait(driver, 90).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, config.prompt_selector))
                )
                print(f"  [OK] 登录成功，输入框可见")
            except:
                print(f"  [FAIL] 登录超时或输入框选择器不匹配")
                print(f"  当前 URL: {driver.current_url}")
                with open(f"logs/debug_{platform_name}_page.html", "w", encoding="utf-8") as f:
                    f.write(driver.page_source)
                print(f"  页面源码已保存至 logs/debug_{platform_name}_page.html")
                return False

        # 步骤 1: 找输入框
        print(f"  [2/4] 查找输入框 (选择器: {config.prompt_selector})...")
        try:
            input_box = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, config.prompt_selector))
            )
            input_box.click()
            input_box.send_keys(TEST_PROMPT)
            print(f"  [OK] 输入框找到，已输入提示词")
        except (TimeoutException, NoSuchElementException) as e:
            print(f"  [FAIL] 找不到输入框!")
            print(f"  当前 URL: {driver.current_url}")
            # 保存页面源码供分析
            with open(f"logs/debug_{platform_name}_page.html", "w", encoding="utf-8") as f:
                f.write(driver.page_source)
            print(f"  页面源码已保存至 logs/debug_{platform_name}_page.html")
            return False

        time.sleep(1)

        # 步骤 2: 找提交按钮
        print(f"  [3/4] 查找提交按钮 (选择器: {config.submit_selector})...")
        try:
            submit_btn = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, config.submit_selector))
            )
            submit_btn.click()
            print(f"  [OK] 提交按钮找到，已点击")
        except (TimeoutException, NoSuchElementException):
            # 可能按 Enter 也能提交
            print(f"  [i] 提交按钮未找到，尝试 Enter 键...")
            try:
                from selenium.webdriver.common.keys import Keys
                input_box.send_keys(Keys.RETURN)
                print(f"  [OK] 已按 Enter")
            except:
                print(f"  [FAIL] 无法提交!")
                return False

        # 提交后检测：是否弹出登录页（文心一言等提交后才要求登录）
        login_words_check = ["扫码登录", "账号登录", "发送验证码", "手机号登录", "sign in", "log in"]
        body_text = driver.find_element(By.TAG_NAME, "body").text[:2000].lower()
        post_login = any(kw in body_text for kw in login_words_check)
        if not post_login:
            login_modals = [".login-modal-mask", ".login-modal", "[class*='login']", "[class*='auth']"]
            for sel in login_modals:
                try:
                    els = driver.find_elements(By.CSS_SELECTOR, sel)
                    if any(el.is_displayed() for el in els):
                        post_login = True
                        break
                except:
                    pass
        if post_login:
            print(f"  [!] 提交后检测到登录页，你有 90 秒时间手动登录...")
            for _ in range(90):
                time.sleep(1)
                body = driver.find_element(By.TAG_NAME, "body").text[:2000].lower()
                if not any(kw in body for kw in login_words_check):
                    print(f"  [OK] 登录成功")
                    break
            else:
                print(f"  [FAIL] 登录超时")
                return False
            time.sleep(3)

        # 步骤 3: 等待回复
        print(f"  [4/4] 等待回复 (超时 {config.wait_seconds}s)...")
        try:
            response_elem = WebDriverWait(driver, config.wait_seconds).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, config.response_selector)
                )
            )
            # 等待内容稳定（额外等待让回复完成，跳过"正在思考中"等中间状态）
            time.sleep(5)

            # 获取所有匹配元素的文本
            for retry in range(3):
                elements = driver.find_elements(By.CSS_SELECTOR, config.response_selector)
                full_text = "\n".join([el.text for el in elements if el.text.strip()])

                # 过滤掉"正在思考中"这类中间状态文本
                skip_keywords = ["正在思考", "思考中", "thinking", "生成中", "writing"]
                if any(kw in full_text for kw in skip_keywords):
                    print(f"  [i] 检测到中间状态，等待最终回复...")
                    time.sleep(8)
                    continue

                if full_text.strip():
                    break
                else:
                    print(f"  [i] 回复元素存在但内容为空，等待重试 ({retry+1}/3)...")
                    time.sleep(5)

            if full_text.strip():
                print(f"  [OK] 回复获取成功 ({len(full_text)} 字符)")
                print(f"  回复内容: {full_text[:100]}")

                # 保存回复后的页面源码，方便后续排查选择器
                try:
                    with open(f"logs/response_{platform_name}.html", "w", encoding="utf-8") as f:
                        f.write(driver.page_source)
                except:
                    pass

                return True
            else:
                print(f"  [FAIL] 回复元素存在但内容为空")

                # 保存空回复时的页面源码
                try:
                    with open(f"logs/response_{platform_name}_empty.html", "w", encoding="utf-8") as f:
                        f.write(driver.page_source)
                    print(f"  页面源码已保存至 logs/response_{platform_name}_empty.html")
                except:
                    pass

                return False

        except TimeoutException:
            print(f"  [FAIL] 等待回复超时 ({config.wait_seconds}s)")
            print(f"  当前 URL: {driver.current_url}")
            print(f"  页面标题: {driver.title}")

            # 保存超时的页面源码
            try:
                with open(f"logs/response_{platform_name}_timeout.html", "w", encoding="utf-8") as f:
                    f.write(driver.page_source)
                print(f"  页面源码已保存至 logs/response_{platform_name}_timeout.html")
            except:
                pass

            return False

    except Exception as e:
        print(f"  [FAIL] 异常: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        try:
            agent.close()
        except:
            pass


def main():
    print("=" * 60)
    print("  BrowserAgent AI 平台选择器实测")
    print(f"  时间: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    print()
    print("  说明:")
    print("  - 浏览器会逐个打开 AI 平台进行测试")
    print("  - 首次使用需手动登录（60秒等待）")
    print("  - 后续测试会自动保持登录状态")
    print("  - 建议逐个平台测试，失败后调整选择器")
    print()

    # 检查 Selenium
    try:
        import selenium
        print(f"  [OK] Selenium 已安装 (版本 {selenium.__version__})")
    except ImportError:
        print("  [FAIL] Selenium 未安装!")
        print("  请运行: pip install selenium webdriver-manager")
        return 1

    # 检查 Chrome
    import shutil
    chrome_path = shutil.which("chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if chrome_path:
        print(f"  [OK] Chrome 已找到: {chrome_path}")
    else:
        print(f"  [WARN] 未检测到 Chrome，请确保已安装 Chrome 浏览器")

    print()

    # 测试每个平台
    results = []
    for config in AI_PLATFORMS:
        print(f"\n>>> 测试: {config.display_name} ({config.url})")
        result = test_platform(config.name)
        results.append((config.display_name, result))

        if result:
            print(f"\n  >>> {config.display_name}: [OK] 选择器有效")
        else:
            print(f"\n  >>> {config.display_name}: [FAIL] 需调整选择器")

        # 清理日志
        import glob
        for f in glob.glob("logs/debug_*.html"):
            try:
                os.remove(f)
            except:
                pass

    # 汇总
    print(f"\n{'='*60}")
    print(f"  测试汇总")
    print(f"{'='*60}\n")

    passed = sum(1 for _, r in results if r)
    for name, result in results:
        status = "[OK]" if result else "[FAIL]"
        print(f"  {status} {name}")

    print(f"\n  结果: {passed}/{len(results)} 通过")

    if passed < len(results):
        print(f"\n  失败平台的排查建议:")
        print(f"  1. 检查 CSS 选择器是否需要更新")
        print(f"  2. 打开平台网页，F12 检查实际元素选择器")
        print(f"  3. 编辑 execution/browser_agent.py 中的 AI_PLATFORMS 配置")
        print(f"  4. debug 页面源码已保存至 logs/debug_*.html")

    print(f"\n{'='*60}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    # 确保 logs 目录存在
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    exit(main())
