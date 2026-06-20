"""
极小化浏览器测试 — 只测试 DeepSeek，全调试输出
"""
import sys, os, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

print("=" * 60)
print("  最小化浏览器测试")
print("=" * 60)

# 1. 启动浏览器
print("\n[1] 启动 Chrome...")
options = Options()
options.add_argument("--no-sandbox")
options.add_argument("--disable-gpu")
options.add_argument("--window-size=1280,800")

service = Service(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)
print(f"  初始 URL: [{driver.current_url}]")

# 2. 导航到百度（测通用导航）
print("\n[2] 导航到 https://www.baidu.com ...")
driver.get("https://www.baidu.com")
print(f"  导航后 URL: [{driver.current_url}]")
print(f"  页面标题: [{driver.title}]")
time.sleep(2)

# 3. 导航到 DeepSeek
print("\n[3] 导航到 https://chat.deepseek.com ...")
driver.get("https://chat.deepseek.com")
print(f"  导航后 URL: [{driver.current_url}]")
print(f"  页面标题: [{driver.title}]")
time.sleep(5)

# 4. 查找输入框
print("\n[4] 查找输入框 (textarea)...")
try:
    input_box = WebDriverWait(driver, 15).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "textarea"))
    )
    print(f"  找到输入框! 标签名: {input_box.tag_name}")

    # 输入文本
    input_box.click()
    input_box.send_keys("你好，请简单回复")
    print("  已输入文本")
    time.sleep(1)

    # 5. 尝试提交
    print("\n[5] 查找提交按钮...")
    try:
        btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
        btn.click()
        print("  已点击提交按钮")
    except:
        print("  按钮未找到，尝试 Enter...")
        from selenium.webdriver.common.keys import Keys
        input_box.send_keys(Keys.RETURN)
        print("  已按 Enter")

    # 6. 等待回复
    print("\n[6] 等待回复 (最长 30s)...")
    try:
        WebDriverWait(driver, 30).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".ds-markdown, .markdown-body, .prose"))
        )
        time.sleep(3)
        elements = driver.find_elements(By.CSS_SELECTOR, ".ds-markdown, .markdown-body, .prose")
        texts = [el.text for el in elements if el.text.strip()]
        print(f"  找到 {len(texts)} 个回复元素")
        if texts:
            print(f"  回复内容: {texts[0][:200]}")
        else:
            print("  回复元素存在但无文本")
    except Exception as e:
        print(f"  等待回复超时: {e}")
        # 保存页面源码
        with open("logs/debug_minimal.html", "w", encoding="utf-8") as f:
            f.write(driver.page_source)
        print("  页面源码已保存到 logs/debug_minimal.html")

except Exception as e:
    print(f"  错误: {e}")
    import traceback
    traceback.print_exc()

# 7. 关闭
print("\n[7] 关闭浏览器")
driver.quit()
print("  完成")
