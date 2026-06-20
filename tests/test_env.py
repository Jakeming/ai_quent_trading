# tests/test_env.py
"""环境验证脚本"""
import sys
print(f"Python版本: {sys.version}")

required_modules = [
    'requests', 'bs4', 'openai', 'pandas', 'numpy',
    'sqlalchemy', 'yaml', 'loguru', 'apscheduler',
    'pyautogui', 'cv2', 'dotenv'
]

missing = []
for mod in required_modules:
    try:
        __import__(mod)
        print(f"✓ {mod}")
    except ImportError:
        print(f"✗ {mod} - 缺失")
        missing.append(mod)

if missing:
    print(f"\n缺少 {len(missing)} 个模块，请运行: pip install -r requirements.txt")
else:
    print("\n环境验证通过！所有依赖已就绪。")