"""
AI 平台 Cookie 设置工具
首次使用前运行一次：手动登录每个 AI 平台，Cookie 自动保存

运行: python scripts/setup_ai_cookies.py
"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from execution.browser_agent import AI_PLATFORMS
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from pathlib import Path

PROFILE_DIR = Path(__file__).parent.parent / "data" / "browser_profile"
PROFILE_DIR.mkdir(parents=True, exist_ok=True)

COOKIE_FILE = PROFILE_DIR / "cookies.json"
STATUS_FILE = PROFILE_DIR / "login_status.json"


def load_status():
    if STATUS_FILE.exists():
        return json.loads(STATUS_FILE.read_text(encoding="utf-8"))
    return {}


def save_status(status):
    STATUS_FILE.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")


def setup_platform(platform, status):
    """打开平台页面让用户手动登录，保存 cookie"""
    print(f"\n{'='*60}")
    print(f"  [{platform.display_name}] 正在打开...")
    print(f"  请在浏览器中完成登录，然后按 Enter 继续")
    print(f"  或输入 s 跳过此平台")
    print(f"{'='*60}")

    opts = Options()
    opts.add_argument(f"--user-data-dir={PROFILE_DIR}")
    opts.add_argument("--start-maximized")
    # 不设置 headless，让用户能看到界面

    driver = webdriver.Chrome(options=opts)
    try:
        driver.get(platform.url)
        print(f"\n  页面已打开: {platform.url}")
        print(f"  请手动登录 {platform.display_name}")
        user_input = input("  登录完成后按 Enter (输入 s 跳过): ")
        if user_input.lower() == "s":
            status[platform.name] = "skipped"
        else:
            status[platform.name] = "ok"
            print(f"  ✓ {platform.display_name} cookie 已保存")
    finally:
        driver.quit()

    save_status(status)


def main():
    print("=" * 60)
    print("  AI 平台 Cookie 设置工具")
    print("  将依次打开 5 个 AI 平台，请分别登录")
    print("  登录后 Cookie 自动保存在 Chrome 用户数据目录")
    print("  后续 AI 分析会自动复用，无需重复登录")
    print("=" * 60)

    status = load_status()

    for platform in AI_PLATFORMS:
        prev = status.get(platform.name)
        if prev == "ok":
            print(f"\n  [{platform.display_name}] 已登录，跳过 (如需重新登录请删除 data/browser_profile)")
            continue
        setup_platform(platform, status)

    print(f"\n{'='*60}")
    print(f"  全部完成！已登录平台:")
    for name, s in status.items():
        if name != "note":
            print(f"    {'✓' if s == 'ok' else '✗'} {name}")
    print(f"  现在可以运行 AI 分析了")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
