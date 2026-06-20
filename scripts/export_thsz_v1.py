"""
同花顺涨停数据自动导出脚本
使用固定相对坐标定位，无图像识别，自适应窗口位置与DPI缩放
"""
import time, subprocess, ctypes, sys, os
from ctypes import wintypes
from pathlib import Path
import traceback

# 声明 DPI 感知，防止鼠标事件被系统缩放干扰（需在 user32 初始化前调用）
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Windows 8.1+
except Exception:
    ctypes.windll.user32.SetProcessDPIAware()       # Windows Vista+

SD = Path(__file__).parent
RD = SD.parent
EXPORT_DIR = RD / "data" / "thsz_export"
TODAY = time.strftime("%Y-%m-%d")
EXPORT_FILE = EXPORT_DIR / (TODAY + "_ztTable.xls")

user32 = ctypes.windll.user32
krnl = ctypes.windll.kernel32

# ================= 核心改动：定义相对坐标（相对于同花顺窗口左上角） =================
# 请确保以下坐标是你在同花顺窗口内量取的相对坐标
SZ_REL = (2187, 1516)        # 搜索框
RIGHT_REL = (80, 330)        # 右键位置
MENU1_REL = (100, 375)       # 显示列表
MENU2_REL = (190, 845)       # 数据导出
MENU3_REL = (520, 420)       # 导出所有数据
FILE_INPUT_REL = (1300, 565) # 路径输入框
NEXT_REL = (1451, 1072)      # 下一步/完成


def get_window_rect(hwnd):
    """获取窗口的绝对矩形坐标 (left, top, right, bottom)"""
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect.left, rect.top, rect.right, rect.bottom


def click_left(x, y, delay=0.3):
    user32.SetCursorPos(x, y)
    time.sleep(0.08)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.05)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(delay)


def click_right(x, y, delay=0.6):
    user32.SetCursorPos(x, y)
    time.sleep(0.08)
    user32.mouse_event(0x0008, 0, 0, 0, 0)
    time.sleep(0.05)
    user32.mouse_event(0x0010, 0, 0, 0, 0)
    time.sleep(delay)


def hover(x, y, delay=0.6):
    user32.SetCursorPos(x, y)
    time.sleep(delay)


VK_CTRL = 0x11; VK_ENTER = 0x0D; VK_V = 0x56; VK_A = 0x41
KD = 0x0000; KU = 0x0002


def press_key(vk, d=0.05):
    user32.keybd_event(vk, 0, KD, 0); time.sleep(d)
    user32.keybd_event(vk, 0, KU, 0); time.sleep(d)


def set_clipboard(text):
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    for _ in range(5):
        if user32.OpenClipboard(0):
            break
        time.sleep(0.3)
    else:
        return False
    user32.EmptyClipboard()
    data = (text + "\0").encode("utf-16-le")
    h = krnl.GlobalAlloc(GMEM_MOVEABLE, len(data))
    if not h:
        user32.CloseClipboard(); return False
    p = krnl.GlobalLock(h)
    if not p:
        krnl.GlobalFree(h); user32.CloseClipboard(); return False
    ctypes.memmove(p, data, len(data))
    krnl.GlobalUnlock(h)
    user32.SetClipboardData(CF_UNICODETEXT, h)
    user32.CloseClipboard()
    return True


def paste_text(text):
    if not set_clipboard(text):
        return False
    user32.keybd_event(VK_CTRL, 0, KD, 0)
    press_key(VK_V)
    user32.keybd_event(VK_CTRL, 0, KU, 0)
    time.sleep(0.2)
    return True


def ctrl_a():
    user32.keybd_event(VK_CTRL, 0, KD, 0)
    press_key(VK_A)
    user32.keybd_event(VK_CTRL, 0, KU, 0)
    time.sleep(0.15)


def send_enter():
    press_key(VK_ENTER, 0.1)


def find_window(keyword):
    found = []
    def enum_proc(hwnd, lp):
        buf = ctypes.create_unicode_buffer(user32.GetWindowTextLengthW(hwnd)+1)
        user32.GetWindowTextW(hwnd, buf, len(buf))
        if buf.value and keyword in buf.value and user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return 1
    WEP = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(WEP(enum_proc), 0)
    return found[0] if found else None


def log(m):
    print(time.strftime("%H:%M:%S") + " | " + m)


def main():
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    log("===== 同花顺涨停导出 =====")

    hp = r"D:\同花顺软件\同花顺\hexinlauncher.exe"
    log("Step 1/6: 启动同花顺...")
    if os.path.exists(hp):
        subprocess.Popen(hp)
        log("等待15秒登录..."); time.sleep(15)
    else:
        log("未找到 " + hp); input("手动启动后按 Enter...")

    log("Step 2/6: 确认同花顺窗口...")
    hwnd = user32.FindWindowW(None, "同花顺")
    if not hwnd:
        hwnd = find_window("同花顺")
    if not hwnd:
        log("未找到同花顺窗口，请手动聚焦窗口后按 Enter...")
        input()
        hwnd = find_window("同花顺")
        if not hwnd:
            log("依然未找到窗口，退出。"); return

    # 核心：获取窗口左上角绝对坐标，用于计算真实点击位置
    win_left, win_top, _, _ = get_window_rect(hwnd)
    log(f"  窗口已就绪，左上角绝对坐标: ({win_left}, {win_top})")

    # 计算绝对坐标 = 窗口基准坐标 + 相对坐标
    SZ = (win_left + SZ_REL[0], win_top + SZ_REL[1])
    RIGHT = (win_left + RIGHT_REL[0], win_top + RIGHT_REL[1])
    MENU1 = (win_left + MENU1_REL[0], win_top + MENU1_REL[1])
    MENU2 = (win_left + MENU2_REL[0], win_top + MENU2_REL[1])
    MENU3 = (win_left + MENU3_REL[0], win_top + MENU3_REL[1])
    FILE_INPUT = (win_left + FILE_INPUT_REL[0], win_top + FILE_INPUT_REL[1])
    NEXT = (win_left + NEXT_REL[0], win_top + NEXT_REL[1])

    log("Step 3/6: 搜索涨停分析...")
    click_left(SZ[0], SZ[1], 0.5)
    time.sleep(2)
    click_left(SZ[0], SZ[1] + 30, 0.5)
    time.sleep(0.3)
    if not paste_text("ZTFX"):
        log(" 剪贴板失败，逐键输入")
        for ch in "ZTFX":
            press_key(ord(ch.upper()))
            time.sleep(0.03)
    time.sleep(1)
    send_enter()
    time.sleep(4)

    log("Step 4/6: 级联菜单...")
    click_right(RIGHT[0], RIGHT[1])
    hover(MENU1[0], MENU1[1])
    hover(MENU2[0], MENU2[1])
    click_left(MENU3[0], MENU3[1], 2)

    log("Step 5/6: 弹窗...")
    time.sleep(2)
    log(" 路径: " + str(EXPORT_FILE))
    click_left(FILE_INPUT[0], FILE_INPUT[1], 0.5)
    time.sleep(0.3); ctrl_a()
    if not paste_text(str(EXPORT_FILE)):
        log(" 剪贴板失败")
    time.sleep(0.5)
    log(" 下一步1..."); click_left(NEXT[0], NEXT[1], 1.5)
    log(" 下一步2..."); click_left(NEXT[0], NEXT[1], 1.5)
    log(" 完成..."); click_left(NEXT[0], NEXT[1], 3)

    if EXPORT_FILE.exists():
        log("成功: " + str(EXPORT_FILE))
    else:
        log("未找到导出文件"); input()

    log("Step 6/6: after_market.py...")
    subprocess.run([sys.executable, str(SD / "after_market.py")], cwd=str(RD))
    log("===== 完成 =====")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log("错误: " + str(e))
        traceback.print_exc()
        input("按 Enter 退出...")