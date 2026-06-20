"""
同花顺涨停数据自动导出脚本
使用 4 个基点仿射变换，实现任意分辨率、任意窗口大小下的精准自适应定位
"""
import time, subprocess, ctypes, sys, os
from ctypes import wintypes
from pathlib import Path
import traceback
import numpy as np

# 声明 DPI 感知
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    ctypes.windll.user32.SetProcessDPIAware()

SD = Path(__file__).parent
RD = SD.parent
EXPORT_DIR = RD / "data" / "thsz_export"
TODAY = time.strftime("%Y-%m-%d")
EXPORT_FILE = EXPORT_DIR / (TODAY + "_ztTable.xls")

user32 = ctypes.windll.user32
krnl = ctypes.windll.kernel32
# 强制清空剪贴板
user32.OpenClipboard(0)
user32.EmptyClipboard()
user32.CloseClipboard()

# ================= 1. 定义基准状态下的相对坐标 =================
BASE_PTS = np.array([
    [0, 0],         # P1: 左上角
    [2559, 0],      # P2: 右上角
    [0, 1527],      # P3: 左下角
    [2559, 1527]    # P4: 右下角
], dtype=np.float32)

# 需要定位的控件在基准状态下的坐标
CONTROLS = {
    "search":      [2297, 1519],
    "right_click": [77, 332],
    "list":        [86, 340],
    "export":      [178, 890],
    "export_all":  [519, 890],
    "path_input":  [1293, 568],
    "next_btn":    [1442, 1074],
    "fix_btn":     [225, 61]  # 添加修正按钮的基准坐标
}


# ================= 2. 核心算法：计算仿射变换矩阵并映射坐标 =================
def calculate_transform_matrix(current_pts):
    """
    根据当前屏幕上的 4 个基点，计算仿射变换矩阵
    current_pts: 当前屏幕上 4 个基点的绝对坐标 (np.array, shape=(4,2))
    """
    # cv2.getAffineTransform 只需要 3 个点，但为了兼容 4 个点，
    # 我们使用 numpy 的最小二乘法计算最优的仿射变换矩阵
    # 仿射变换公式: x' = a*x + b*y + c, y' = d*x + e*y + f
    A = []
    B = []
    for i in range(4):
        x, y = BASE_PTS[i]
        x_prime, y_prime = current_pts[i]
        A.append([x, y, 1, 0, 0, 0])
        B.append(x_prime)
        A.append([0, 0, 0, x, y, 1])
        B.append(y_prime)
    
    A = np.array(A, dtype=np.float32)
    B = np.array(B, dtype=np.float32)
    
    # 求解线性方程组得到变换参数
    params, _, _, _ = np.linalg.lstsq(A, B, rcond=None)
    return params


def transform_point(params, point):
    """使用变换矩阵将基准坐标转换为当前绝对坐标"""
    x, y = point
    x_prime = params[0] * x + params[1] * y + params[2]
    y_prime = params[3] * x + params[4] * y + params[5]
    return int(round(x_prime)), int(round(y_prime))


# ================= 3. 获取当前窗口的 4 个基点绝对坐标 =================
def get_current_base_points(hwnd):
    """
    获取同花顺窗口当前客户区的 4 个角绝对坐标
    这里使用 ClientToScreen 获取客户区的真实边界
    """
    rect = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    
    # 客户区的 4 个角相对坐标
    client_corners = np.array([
        [rect.left, rect.top],
        [rect.right, rect.top],
        [rect.left, rect.bottom],
        [rect.right, rect.bottom]
    ], dtype=np.float32)
    
    # 转换为屏幕绝对坐标
    abs_corners = []
    for pt in client_corners:
        p = wintypes.POINT(int(pt[0]), int(pt[1]))
        user32.ClientToScreen(hwnd, ctypes.byref(p))
        abs_corners.append([p.x, p.y])
        
    return np.array(abs_corners, dtype=np.float32)


# ================= 4. 基础鼠标与键盘操作 =================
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

def set_clipboard(text, max_retries=10):
    """带强制重试的剪贴板写入，解决被其他软件占用的问题"""
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    
    for attempt in range(max_retries):
        if user32.OpenClipboard(0):
            try:
                user32.EmptyClipboard()
                data = (text + "\0").encode("utf-16-le")
                h = krnl.GlobalAlloc(GMEM_MOVEABLE, len(data))
                if not h: return False
                p = krnl.GlobalLock(h)
                if not p:
                    krnl.GlobalFree(h)
                    return False
                ctypes.memmove(p, data, len(data))
                krnl.GlobalUnlock(h)
                user32.SetClipboardData(CF_UNICODETEXT, h)
                return True
            finally:
                user32.CloseClipboard()
        else:
            log(f"  剪贴板被占用，等待重试 ({attempt+1}/{max_retries})...")
            time.sleep(0.3)
            
    log("  警告: 剪贴板彻底无法打开！")
    return False


def paste_text(text, fallback_key_by_key=False):
    """粘贴文本，支持失败后逐键输入的备用方案"""
    success = set_clipboard(text)
    
    if success:
        user32.keybd_event(VK_CTRL, 0, KD, 0)
        press_key(VK_V)
        user32.keybd_event(VK_CTRL, 0, KU, 0)
        time.sleep(0.2)
        return True
    else:
        # 如果剪贴板彻底失败，且开启了备用方案，则逐键输入
        if fallback_key_by_key:
            log("  启用备用方案: 逐键输入路径...")
            for ch in text:
                # 处理特殊字符如冒号、斜杠、反斜杠
                vk = ord(ch.upper())
                if ch in ":\\/.-_":
                    press_key(vk, 0.02)
                else:
                    # 处理大小写
                    if ch.isupper():
                        user32.keybd_event(0x10, 0, KD, 0) # Shift Down
                        press_key(vk, 0.02)
                        user32.keybd_event(0x10, 0, KU, 0) # Shift Up
                    else:
                        press_key(vk, 0.02)
                time.sleep(0.01)
            return True
        return False

def ctrl_a():
    user32.keybd_event(VK_CTRL, 0, KD, 0)
    press_key(VK_A)
    user32.keybd_event(VK_CTRL, 0, KU, 0)
    time.sleep(0.15)

def send_enter(): press_key(VK_ENTER, 0.1)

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

def log(m): print(time.strftime("%H:%M:%S") + " | " + m)

def type_path(path_str):
    """
    使用系统 API 自动解析字符并逐键输入，完美处理所有特殊字符
    """
    log(" 正在逐键输入路径...")
    for ch in path_str:
        # 调用系统 API 获取该字符对应的虚拟键码和 Shift 状态
        # 返回值低位是 VK 码，高位是 Shift/Ctrl/Alt 状态
        vk_scan = user32.VkKeyScanW(ord(ch))
        vk = vk_scan & 0xFF
        shift_state = (vk_scan >> 8) & 0xFF
        
        # 如果该字符需要按 Shift
        if shift_state & 0x01:
            user32.keybd_event(0x10, 0, KD, 0)  # Shift Down
            
        press_key(vk, 0.02)
        
        if shift_state & 0x01:
            user32.keybd_event(0x10, 0, KU, 0)  # Shift Up
            
        time.sleep(0.01)  # 字符间微小停顿

def scroll_and_load(pos, max_scrolls=600, load_time=10):
    """
    通过键盘下键滚动列表，强制加载所有数据
    :param pos: 主函数中计算好的坐标映射字典
    :param max_scrolls: 最大滚动次数，确保覆盖所有数据
    :param load_time: 滚到底部后等待数据渲染的时间
    """
    log("Step 3.5/6: 开始滚动加载所有数据...")
    
    # 1. 按下键滚动列表
    for i in range(max_scrolls):
        # 发送下键 (虚拟键码 0x28)
        user32.keybd_event(0x28, 0, 0, 0)   # Key Down
        time.sleep(0.01)
        user32.keybd_event(0x28, 0, 0x0002, 0)   # Key Up
        
        # 每按 23 次（刚好一页的数据量），点击一次修正按钮
        if (i + 1) % 23 == 0: 
            log(f"  已滚动 {i+1} 行 (一页)，点击修正按钮刷新...")
            
            # 点击修正按钮
            click_left(pos["fix_btn"][0], pos["fix_btn"][1], 0.5)
            
            # 修正后稍微多等一会儿，让数据刷新
            time.sleep(0.5)

    # 2. 滚动结束后，等待数据完全渲染
    log(f" 数据滚动完成，等待 {load_time} 秒确保渲染...")
    time.sleep(load_time)
    
# ================= 5. 主执行逻辑 =================
def main():
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    log("===== 同花顺涨停导出 (多点自适应版) =====")

    hp = r"D:\同花顺软件\同花顺\hexinlauncher.exe"
    log("Step 1/7: 启动同花顺...")
    if os.path.exists(hp):
        subprocess.Popen(hp)
        log("等待15秒登录..."); time.sleep(15)
    else:
        log("未找到 " + hp); input("手动启动后按 Enter...")

    log("Step 2/7: 确认同花顺窗口并计算变换矩阵...")
    hwnd = user32.FindWindowW(None, "同花顺")
    if not hwnd: hwnd = find_window("同花顺")
    if not hwnd:
        log("未找到同花顺窗口，请手动聚焦窗口后按 Enter...")
        input()
        hwnd = find_window("同花顺")
        if not hwnd: log("依然未找到窗口，退出。"); return

    # 核心：获取当前窗口 4 个基点，计算变换矩阵
    current_pts = get_current_base_points(hwnd)
    params = calculate_transform_matrix(current_pts)
    log(f"  窗口就绪，当前基点: {current_pts.tolist()}")

    # 核心：动态计算所有控件的当前绝对坐标
    pos = {}
    for name, base_pt in CONTROLS.items():
        pos[name] = transform_point(params, base_pt)
        log(f"  [{name}] 动态计算坐标: {pos[name]}")

    log("Step 3/7: 搜索涨停分析...")
    click_left(pos["search"][0], pos["search"][1], 0.5)
    time.sleep(2)
    # 如果剪贴板失败，逐键输入
    if not paste_text("ZTFX"):
        log(" 剪贴板失败，逐键输入")
        
        # 1. 锁定输入法状态，防止触发系统切换热键
        user32.keybd_event(0x10, 0, KD, 0)  # Shift Down
        user32.keybd_event(0x10, 0, KU, 0)  # Shift Up
        
        for ch in "ZTFX":
            press_key(ord(ch.upper()))
            time.sleep(0.05)  # 稍微增加一点间隔，给同花顺搜索框反应时间
            
    time.sleep(1)
    send_enter()

    # 数据滚动加载
    scroll_and_load(pos, max_scrolls=600, load_time=10)
    time.sleep(10)
    log("Step 5/7: 级联菜单...")
    click_right(pos["right_click"][0], pos["right_click"][1])
    hover(pos["list"][0], pos["list"][1])
    hover(pos["export"][0], pos["export"][1])
    click_left(pos["export_all"][0], pos["export_all"][1], 2)

    log("Step 6/7: 弹窗...")
    time.sleep(4)
    log(" 路径: " + str(EXPORT_FILE))
    
    # 1. 点击路径输入框，确保焦点在里面
    click_left(pos["path_input"][0], pos["path_input"][1], 0.5)
    time.sleep(0.3)
    
    # 2. 全选原有内容（防止路径拼接错误）
    ctrl_a()
    time.sleep(0.2)
    
    # 3. 直接逐键输入路径（彻底抛弃剪贴板）
    type_path(str(EXPORT_FILE))
    
    time.sleep(0.5)
    
    log(" 下一步1..."); 
    click_left(pos["next_btn"][0], pos["next_btn"][1], 1.5)
    log(" 下一步2..."); 
    click_left(pos["next_btn"][0], pos["next_btn"][1], 1.5)
    log(" 完成..."); 
    click_left(pos["next_btn"][0], pos["next_btn"][1], 3)

    if EXPORT_FILE.exists(): log("成功: " + str(EXPORT_FILE))
    else: log("未找到导出文件"); input()

    log("Step 7/7: after_market.py...")
    subprocess.run([sys.executable, str(SD / "after_market.py")], cwd=str(RD))
    log("===== 完成 =====")

if __name__ == "__main__":
    try: main()
    except Exception as e:
        log("错误: " + str(e))
        traceback.print_exc()
        input("按 Enter 退出...")