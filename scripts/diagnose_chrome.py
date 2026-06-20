"""
Chrome + Selenium 基础诊断脚本
先验证浏览器是否能正常工作，再测试 AI 平台
"""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def diagnose():
    print("=" * 60)
    print("  Chrome + Selenium 基础诊断")
    print("=" * 60)

    # 1. 检查 Selenium 安装
    print("\n[1/5] 检查 Selenium...")
    try:
        import selenium
        print(f"  OK: Selenium {selenium.__version__}")
    except ImportError:
        print("  FAIL: Selenium 未安装 (pip install selenium)")
        return False

    # 2. 检查 Chrome 浏览器
    print("\n[2/5] 检查 Chrome 浏览器...")
    import shutil
    chrome_found = False
    for name in ["chrome", "chromium", "chromium-browser", "google-chrome"]:
        path = shutil.which(name)
        if path:
            print(f"  OK: {name} -> {path}")
            chrome_found = True

    if not chrome_found:
        print("  WARN: 未在 PATH 中找到 Chrome")
        print("  尝试检查默认安装路径...")
        default_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]
        for p in default_paths:
            if os.path.exists(p):
                print(f"  OK: {p}")
                chrome_found = True
                break
        if not chrome_found:
            print("  FAIL: Chrome 未安装或未找到")

    # 3. 检查 ChromeDriver
    print("\n[3/5] 检查 ChromeDriver...")
    try:
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager
        driver_path = ChromeDriverManager().install()
        print(f"  OK: ChromeDriver -> {driver_path}")
    except ImportError:
        print("  WARN: webdriver_manager 未安装 (pip install webdriver-manager)")
        # 尝试找系统 ChromeDriver
        chrome_driver = shutil.which("chromedriver")
        if chrome_driver:
            print(f"  OK: chromedriver -> {chrome_driver}")
        else:
            print("  FAIL: 未找到 ChromeDriver")
    except Exception as e:
        print(f"  FAIL: ChromeDriver 安装失败: {e}")

    # 4. 尝试启动浏览器
    print("\n[4/5] 尝试启动浏览器...")
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options

        options = Options()
        options.add_argument("--no-sandbox")

        # Selenium 4.6+ 内置 Selenium Manager，无需 webdriver_manager
        driver = webdriver.Chrome(options=options)
        print(f"  OK: 浏览器已启动")
        print(f"  初始 URL: {driver.current_url}")

        # 5. 尝试访问百度
        print("\n[5/5] 尝试访问网页...")
        driver.get("https://www.baidu.com")
        print(f"  OK: 页面加载完成")
        print(f"  当前 URL: {driver.current_url}")
        print(f"  页面标题: {driver.title}")

        driver.quit()
        print("\n  诊断结论: 浏览器工作正常，可以运行 AI 平台测试!")
        return True

    except Exception as e:
        print(f"  FAIL: {e}")
        import traceback
        traceback.print_exc()
        print("\n  诊断结论: 浏览器无法正常启动，请检查 Chrome 安装")
        print("  建议: 重新安装 Chrome 或运行 chrome://settings/help 检查版本")
        return False


if __name__ == "__main__":
    success = diagnose()
    print(f"\n{'='*60}")
    print(f"  诊断结果: {'通过' if success else '失败'}")
    print(f"{'='*60}")
    exit(0 if success else 1)
