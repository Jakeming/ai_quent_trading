"""
同花顺涨停数据自动导出脚本
使用 4 个基点仿射变换，实现任意分辨率、任意窗口大小下的精准自适应定位
"""
import time, subprocess, ctypes, sys, os
from ctypes import wintypes
from pathlib import Path
import traceback
import numpy as np
import cv2
from mss import MSS
from datetime import datetime
import pytesseract
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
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

# ===================== OpenCV 局部模板匹配工具（仅用于右键菜单按钮） =====================
sct = MSS()
MATCH_THRESHOLD = 0.75
TEMPLATE_DIR = Path(__file__).parent / "templates"
TEMPLATE_DIR.mkdir(exist_ok=True)

# 日历面板屏幕有效边界
CAL_SCR_MIN_X = 1202
CAL_SCR_MAX_X = 1501
CAL_SCR_MIN_Y = 177
CAL_SCR_MAX_Y = 415

def is_valid_calendar_pos(x, y):
    """校验匹配到的屏幕坐标是否落在日历面板内"""
    return CAL_SCR_MIN_X <= x <= CAL_SCR_MAX_X and CAL_SCR_MIN_Y <= y <= CAL_SCR_MAX_Y

def get_window_screen_rect(hwnd):
    """获取窗口屏幕坐标范围 (left,top,right,bottom)"""
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect.left, rect.top, rect.right, rect.bottom


def match_template_in_window(hwnd, template_name: str, threshold=None):
    """在指定窗口截图内匹配模板，返回屏幕中心点坐标"""
    l, t, r, b = get_window_screen_rect(hwnd)
    win_w = r - l
    win_h = b - t

    is_calendar_num = template_name.startswith("day_") or template_name.startswith("month_") or template_name.startswith("year_")

    # 【修复1】只有日历数字才截取日历区域，其他全屏截图
    if is_calendar_num:
        crop_left_win = 1202
        crop_top_win = 177
        crop_right_win = 1501
        crop_bottom_win = 415
        scr_l = l + crop_left_win
        scr_t = t + crop_top_win
        scr_w = crop_right_win - crop_left_win
        scr_h = crop_bottom_win - crop_top_win
        monitor = {"left": scr_l, "top": scr_t, "width": scr_w, "height": scr_h}
    else:
        monitor = {"left": l, "top": t, "width": win_w, "height": win_h}

    screen_img = np.array(sct.grab(monitor))
    img_bgr = cv2.cvtColor(screen_img, cv2.COLOR_BGRA2BGR)
    tpl_path = str(TEMPLATE_DIR / f"{template_name}.png")

    if not os.path.exists(tpl_path):
        log(f"模板缺失：{tpl_path}")
        return None

    template = cv2.imread(tpl_path)

    max_val = -1
    max_loc = None
    best_w, best_h = 0, 0

    if is_calendar_num:
        gray_img = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        _, gray_img = cv2.threshold(gray_img, 180, 255, cv2.THRESH_BINARY_INV)

        gray_tpl = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
        _, gray_tpl = cv2.threshold(gray_tpl, 180, 255, cv2.THRESH_BINARY_INV)

        # 多尺度匹配
        for scale in np.linspace(0.8, 1.8, 10):
            w = int(gray_tpl.shape[1] * scale)
            h = int(gray_tpl.shape[0] * scale)
            if w == 0 or h == 0: continue

            resized_tpl = cv2.resize(gray_tpl, (w, h), interpolation=cv2.INTER_NEAREST)
            if resized_tpl.shape[0] > gray_img.shape[0] or resized_tpl.shape[1] > gray_img.shape[1]:
                continue

            res = cv2.matchTemplate(gray_img, resized_tpl, cv2.TM_CCOEFF_NORMED)
            _, val, _, loc = cv2.minMaxLoc(res)

            if val > max_val:
                max_val = val
                max_loc = loc
                best_w, best_h = w, h
    else:
        # 【普通控件】直接彩色匹配
        h_tpl, w_tpl = template.shape[:2]
        res = cv2.matchTemplate(img_bgr, template, cv2.TM_CCOEFF_NORMED)
        _, val, _, loc = cv2.minMaxLoc(res)
        max_val = val
        max_loc = loc
        best_w, best_h = w_tpl, h_tpl

    use_thresh = threshold if threshold is not None else MATCH_THRESHOLD
    if max_val < use_thresh:
        log(f"{template_name} 匹配置信度不足 {max_val:.2f}，判定阈值{use_thresh:.2f}")
        return None

    # 【修复2】坐标计算也要根据是否为日历数字来区分
    if is_calendar_num:
        crop_left_win = 1202
        crop_top_win = 177
        scr_l = l + crop_left_win
        scr_t = t + crop_top_win
        screen_x = scr_l + max_loc[0] + best_w // 2
        screen_y = scr_t + max_loc[1] + best_h // 2
    else:
        screen_x = l + max_loc[0] + best_w // 2
        screen_y = t + max_loc[1] + best_h // 2

    log(f"图像匹配 {template_name} 成功，坐标({screen_x},{screen_y}) 置信度:{max_val:.2f} 判定阈值:{use_thresh:.2f}")
    return (screen_x, screen_y)


def get_calendar_panel_region(pos):
    """根据日历图标精准坐标，向外扩展区域截取完整日历弹窗画面"""
    if "date_icon" not in pos or not pos["date_icon"]:
        log("无日历图标坐标，无法截取日历面板")
        return None

    x, y = pos["date_icon"]
    pad_left = -20
    pad_top = 30
    width = 450
    height = 420
    return {"left": x + pad_left, "top": y + pad_top, "width": width, "height": height}


def match_multi_template(hwnd, template_list, threshold=0.48, retry=3):
    for temp in template_list:
        pos = match_template_retry(hwnd, temp, threshold, retry)
        if pos:
            return pos
    return None

def match_template_retry(hwnd, template_name, threshold=None, retry=3, sleep_sec=1):
    log(f"【进入match_template_retry】模板:{template_name},自定义阈值:{threshold},重试次数:{retry}")
    for i in range(retry):
        log(f"----第{i+1}轮匹配开始----")
        try:
            log(f"调用底层match_template_in_window，hwnd有效")
            pos = match_template_in_window(hwnd, template_name, threshold=threshold)
            log(f"底层匹配执行完毕，返回结果:{pos}")
        except Exception as e:
            log(f"底层匹配抛出异常: {repr(e)}")
            pos = None

        if pos:
            use_thresh = threshold if threshold is not None else MATCH_THRESHOLD
            log(f"模板{template_name}匹配成功，第{i+1}次重试，判定阈值{use_thresh:.2f}")
            return pos
        log(f"匹配{template_name}失败，等待{sleep_sec}s重试")
        time.sleep(sleep_sec)
    use_thresh = threshold if threshold is not None else MATCH_THRESHOLD
    log(f"模板{template_name}匹配全部重试失败，判定阈值{use_thresh:.2f}")
    return None

# OCR全局配置
OCR_CONFIG = '--psm 6 -c tessedit_char_whitelist=0123456789'

def ocr_find_text_pos(monitor, target_text):
    """
    截取指定区域截图，OCR识别，返回目标文字中心点屏幕坐标
    monitor: mss截图区域字典
    target_text: 需要识别的文字，如"2026"、"6"、"18"
    返回 (screen_x, screen_y) / None
    """
    img = np.array(sct.grab(monitor))
    img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    # 灰度二值化增强识别率
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)
    # OCR识别带坐标
    data = pytesseract.image_to_data(binary, config=OCR_CONFIG, output_type=pytesseract.Output.DICT)
    left_offset = monitor["left"]
    top_offset = monitor["top"]
    # 遍历识别块匹配文字
    for i in range(len(data["text"])):
        txt = data["text"][i].strip()
        if txt == str(target_text):
            x = data["left"][i] + data["width"][i] // 2 + left_offset
            y = data["top"][i] + data["height"][i] // 2 + top_offset
            log(f"OCR识别文字 {target_text} 坐标:({x},{y})")
            return (x, y)
    log(f"OCR未识别到文字: {target_text}")
    return None

def ocr_find_text_retry(pos, target_text, retry=3, wait=0.6):
    """识别失败自动重试，适配弹窗渲染延迟"""
    for i in range(retry):
        region = get_calendar_panel_region(pos)
        if not region:
            time.sleep(wait)
            continue
        pos_ocr = ocr_find_text_pos(region, target_text)
        if pos_ocr:
            return pos_ocr
        log(f"OCR识别{target_text}第{i+1}次失败，等待重试")
        time.sleep(wait)
    return None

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
    "export":      [180, 846],
    "export_all":  [520, 846],
    "path_input":  [1293, 568],
    "next_btn":    [1442, 1074],
    "fix_btn":     [225, 61],
    "date_icon":   [1487, 134],
    "date_ym_btn": [1334, 188],
}

# 月份基准坐标
MONTH_COORDS = {
    1: [1224, 246], 2: [1296, 246], 3: [1369, 246], 4: [1424, 246],
    5: [1224, 302], 6: [1296, 302], 7: [1369, 302], 8: [1424, 302],
    9: [1224, 360], 10: [1296, 360], 11: [1369, 360], 12: [1424, 360],
}

# 年份基准坐标
YEAR_COORDS = {
    2023: [1224, 302], 2024: [1296, 302], 2025: [1369, 302], 2026: [1424, 302],
}

# 日期列坐标
DAY_X = {"Monday": 1209, "Tuesday": 1250, "Wednesday": 1293, "Thursday": 1335, "Friday": 1375}
# 每星期的行 Y 坐标（最多6行）
WEEK_Y = [255, 278, 302, 325, 350, 375]


# ================= 2. 核心算法：计算仿射变换矩阵并映射坐标 =================
def calculate_transform_matrix(current_pts):
    """
    根据当前屏幕上的 4 个基点，计算仿射变换矩阵
    current_pts: 当前屏幕上 4 个基点的绝对坐标 (np.array, shape=(4,2))
    """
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
        if fallback_key_by_key:
            log("  启用备用方案: 逐键输入路径...")
            for ch in text:
                vk = ord(ch.upper())
                if ch in ":\\/.-_":
                    press_key(vk, 0.02)
                else:
                    if ch.isupper():
                        user32.keybd_event(0x10, 0, KD, 0)
                        press_key(vk, 0.02)
                        user32.keybd_event(0x10, 0, KU, 0)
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
    """使用系统 API 自动解析字符并逐键输入"""
    log(" 正在逐键输入路径...")
    for ch in path_str:
        vk_scan = user32.VkKeyScanW(ord(ch))
        vk = vk_scan & 0xFF
        shift_state = (vk_scan >> 8) & 0xFF

        if shift_state & 0x01:
            user32.keybd_event(0x10, 0, KD, 0)  # Shift Down

        press_key(vk, 0.02)

        if shift_state & 0x01:
            user32.keybd_event(0x10, 0, KU, 0)  # Shift Up

        time.sleep(0.01)

def scroll_and_load(pos, max_scrolls=600, load_time=10):
    """通过键盘下键滚动列表，强制加载所有数据"""
    for i in range(max_scrolls):
        user32.keybd_event(0x28, 0, 0, 0)   # Key Down
        time.sleep(0.01)
        user32.keybd_event(0x28, 0, 0x0002, 0)   # Key Up

        if (i + 1) % 23 == 0:
            log(f"  已滚动 {i+1} 行 (一页)，点击修正按钮刷新...")
            click_left(pos["fix_btn"][0], pos["fix_btn"][1], 0.5)
            time.sleep(0.5)

    log(f" 数据滚动完成，等待 {load_time} 秒确保渲染...")
    time.sleep(load_time)

def get_current_ym():
    """获取当前系统年月"""
    now = datetime.now()
    return now.year, now.month

# ========== 修复后的日期选择函数 ==========
def select_date(hwnd, pos, target_date):
    """使用OCR备用方案选择日期，确保在模板匹配失败时也能完成日期选择"""
    import calendar

    log(f"  模板图片匹配选择日期: {target_date}")
    target_year = target_date.year
    target_month = target_date.month
    target_day = target_date.day
    curr_year, curr_month = get_current_ym()
    log(f"  目标日期：{target_year}年{target_month}月{target_day}日，当前年月：{curr_year}年{curr_month}月")
    log(f"  打开日历弹窗")

    # 1. 打开日历弹窗（直接使用外层传入的精准坐标，避免误点导致弹窗一闪而逝）
    date_icon_pos = pos["date_icon"]
    if not date_icon_pos:
        log("无日历图标坐标")
        return False
    click_left(*date_icon_pos, delay=1.0)


    # ========== 分支1：当前年月，直接匹配日期 ==========
    if target_year == curr_year and target_month == curr_month:
        log(f"目标为本月，尝试匹配日期图片 day_{target_day}")
        day_template = f"day_{target_day}"

        # 先尝试模板匹配
        day_pos = match_template_retry(hwnd, day_template, threshold=0.48, retry=3, sleep_sec=1.5)

        # 坐标校验
        if day_pos and is_valid_calendar_pos(*day_pos):
            click_left(*day_pos, delay=0.5)
            log(f"模板匹配成功，日历选择完成 {target_year}-{target_month:02d}-{target_day:02d}")
            time.sleep(5)
            return True
        elif day_pos:
            log(f"匹配坐标{day_pos}超出日历面板范围，干扰匹配")

        # ========== 模板匹配失败，启用OCR备用方案 ==========
        log("模板匹配失败，启用OCR备用方案识别日期")

        # 使用OCR识别目标日期
        day_pos_ocr = ocr_find_text_retry(pos, str(target_day), retry=3, wait=0.8)
        if day_pos_ocr and is_valid_calendar_pos(*day_pos_ocr):
            click_left(*day_pos_ocr, delay=0.5)
            log(f"OCR识别成功，日历选择完成 {target_year}-{target_month:02d}-{target_day:02d}")
            time.sleep(5)
            return True
        else:
            log("OCR也无法识别到日期，尝试坐标计算方案")

            # 使用日历坐标计算方案
            first_weekday = calendar.weekday(target_year, target_month, 1)  # 0=周一
            week_index = (target_day - 1 + first_weekday) // 7
            weekday_name = calendar.day_name[calendar.weekday(target_year, target_month, target_day)]

            if weekday_name in DAY_X and week_index < len(WEEK_Y):
                dx = pos["_day_x"].get(weekday_name, DAY_X[weekday_name])
                dy = pos["_week_y"][week_index] if week_index < len(pos["_week_y"]) else WEEK_Y[week_index]
                # 需要使用pos中的变换后坐标
                calendar_x, calendar_y = pos.get("date_icon", (0, 0))
                # 基于date_icon的位置计算日期位置（这里简化处理）
                click_left(dx, dy, 0.5)
                log(f"使用坐标计算点击日期: ({dx},{dy}) 第{week_index+1}周 {weekday_name}")
                time.sleep(5)
                return True

        log(f"所有方案均失败，无法选择日期 {target_day}")
        return False

    # ========== 点击年月下拉 ==========
    log(f"目标非本月，点击年月下拉面板")
    ym_btn_pos = pos["date_ym_btn"]
    click_left(ym_btn_pos[0], ym_btn_pos[1], 0.8)
    time.sleep(0.2)

    # ========== 分支2：同年不同月 ==========
    if target_year == curr_year:
        log(f"目标为本年，尝试匹配月份图片 month_{target_month}")
        month_template = f"month_{target_month}"
        month_pos = match_template_retry(hwnd, month_template, threshold=0.65, retry=3, sleep_sec=1.5)

        if not month_pos:
            log(f"月份模板匹配失败，尝试OCR识别月份")
            month_pos = ocr_find_text_retry(pos, str(target_month), retry=3, wait=0.8)
        if not month_pos:
            log(f"模板匹配失败：未找到月份 {target_month}")
            return False

        click_left(*month_pos, delay=0.8)
        time.sleep(2)

        log(f"匹配日期图片 day_{target_day}")
        day_template = f"day_{target_day}"
        day_pos = match_template_retry(hwnd, day_template, threshold=0.48, retry=3, sleep_sec=1.5)

        if day_pos and is_valid_calendar_pos(*day_pos):
            click_left(*day_pos, delay=0.5)
            log(f"日历选择完成 {target_year}-{target_month:02d}-{target_day:02d}")
            time.sleep(2)
            return True
        else:
            # OCR备用
            day_pos_ocr = ocr_find_text_retry(pos, str(target_day), retry=3, wait=0.8)
            if day_pos_ocr:
                click_left(*day_pos_ocr, delay=0.5)
                log(f"OCR识别成功，日历选择完成 {target_year}-{target_month:02d}-{target_day:02d}")
                time.sleep(2)
                return True

        log(f"未找到日期 {target_day}")
        return False

    # ========== 分支3：跨年份 ==========
    log(f"目标非本年，二次点击年月下拉进入年份选择")
    click_left(ym_btn_pos[0], ym_btn_pos[1], 0.8)
    time.sleep(1)

    log(f"匹配年份图片 year_{target_year}")
    year_template = f"year_{target_year}"
    year_pos = match_template_retry(hwnd, year_template, threshold=0.65, retry=3, sleep_sec=1.5)

    if not year_pos:
        log(f"年份模板匹配失败，尝试OCR识别年份")
        year_pos = ocr_find_text_retry(pos, str(target_year), retry=3, wait=0.8)

    if not year_pos:
        log(f"模板匹配失败：未找到年份 {target_year}")
        return False
    click_left(*year_pos, delay=0.8)
    time.sleep(1)

    log(f"匹配月份图片 month_{target_month}")
    month_template = f"month_{target_month}"
    month_pos = match_template_retry(hwnd, month_template, threshold=0.65, retry=3, sleep_sec=1.5)

    if not month_pos:
        log(f"月份模板匹配失败，尝试OCR识别月份")
        month_pos = ocr_find_text_retry(pos, str(target_month), retry=3, wait=0.8)

    if not month_pos:
        log(f"模板匹配失败：未找到月份 {target_month}")
        return False
    click_left(*month_pos, delay=0.8)
    time.sleep(1)

    log(f"匹配日期图片 day_{target_day}")
    day_template = f"day_{target_day}"
    day_pos = match_template_retry(hwnd, day_template, threshold=0.48, retry=3, sleep_sec=1.5)

    if day_pos and is_valid_calendar_pos(*day_pos):
        click_left(*day_pos, delay=0.5)
        log(f"日历选择完成 {target_year}-{target_month:02d}-{target_day:02d}")
        time.sleep(1)
        return True
    else:
        day_pos_ocr = ocr_find_text_retry(pos, str(target_day), retry=3, wait=0.8)
        if day_pos_ocr:
            click_left(*day_pos_ocr, delay=0.5)
            log(f"OCR识别成功，日历选择完成 {target_year}-{target_month:02d}-{target_day:02d}")
            time.sleep(1)
            return True

    log(f"未找到日期 {target_day}")
    return False


def main_with_date(target_date_str):
    """带日期参数的主函数，导出指定日期的数据"""
    from datetime import date as dt_date
    try:
        target_date = dt_date.fromisoformat(target_date_str)
    except:
        log(f"日期格式错误: {target_date_str}")
        return

    global EXPORT_FILE, TODAY
    TODAY = target_date_str
    EXPORT_FILE = EXPORT_DIR / (TODAY + "_ztTable.xls")

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    log(f"===== 同花顺涨停导出 ({target_date_str}) =====")

    hp = r"D:\同花顺软件\同花顺\hexinlauncher.exe"
    log("Step 1/7: 启动同花顺...")
    if os.path.exists(hp):
        subprocess.Popen(hp)
        log("等待15秒登录..."); time.sleep(5)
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

    current_pts = get_current_base_points(hwnd)
    params = calculate_transform_matrix(current_pts)
    log(f"  窗口就绪，当前基点: {current_pts.tolist()}")

    pos = {}
    for name, base_pt in CONTROLS.items():
        pos[name] = transform_point(params, base_pt)

    for y, coords in YEAR_COORDS.items():
        YEAR_COORDS[y] = transform_point(params, coords)
    for m, coords in MONTH_COORDS.items():
        MONTH_COORDS[m] = transform_point(params, coords)
    for dow, x in DAY_X.items():
        DAY_X[dow] = transform_point(params, (x, 0))[0]

    log("Step 3/7: 搜索涨停分析...")
    click_left(pos["search"][0], pos["search"][1], 0.5)
    time.sleep(1)
    if not paste_text("ZTFX"):
        log(" 剪贴板失败，逐键输入")
        user32.keybd_event(0x10, 0, KD, 0)
        user32.keybd_event(0x10, 0, KU, 0)
        for ch in "ZTFX":
            press_key(ord(ch.upper()))
            time.sleep(0.05)
    time.sleep(0.4)
    send_enter()

    log("Step 3.5/7: 选择日期...")
    if not select_date(hwnd, pos, target_date):
        log("日期选择失败，跳过")
        return

    log("Step 4/7: 数据滚动加载...")
    scroll_and_load(pos, max_scrolls=600, load_time=10)
    time.sleep(3)

    log("Step 5/7: 级联菜单...")
    click_right(pos["right_click"][0], pos["right_click"][1])
    hover(pos["list"][0], pos["list"][1])
    time.sleep(0.8)

    export_btn_pos = match_template_in_window(hwnd, "export")
    if not export_btn_pos:
        log("未识别右键菜单【导出】按钮，流程终止")
        return
    hover(*export_btn_pos, delay=0.8)

    export_all_btn_pos = match_template_in_window(hwnd, "export_all")
    if not export_all_btn_pos:
        log("未识别右键菜单【导出全部】按钮，流程终止")
        return
    click_left(*export_all_btn_pos, delay=2)

    log("Step 6/7: 弹窗...")
    time.sleep(1)
    log(" 路径: " + str(EXPORT_FILE))
    click_left(pos["path_input"][0], pos["path_input"][1], 0.5)
    time.sleep(0.3)
    ctrl_a()
    time.sleep(0.2)
    type_path(str(EXPORT_FILE))
    time.sleep(0.5)

    log(" 下一步1..."); click_left(pos["next_btn"][0], pos["next_btn"][1], 1.5)
    log(" 下一步2..."); click_left(pos["next_btn"][0], pos["next_btn"][1], 1.5)
    time.sleep(1.5)
    log(" 完成..."); click_left(pos["next_btn"][0], pos["next_btn"][1], 3)

    if EXPORT_FILE.exists(): log("成功: " + str(EXPORT_FILE))
    else: log("未找到导出文件")

    log("===== 完成 =====")

def init_session():
    """
    启动同花顺一次，完成：启动软件 → 找窗口 → 计算变换矩阵 → 搜索涨停分析。
    返回 (hwnd, pos, params)，供后续循环复用。
    """
    hp = r"D:\同花顺软件\同花顺\hexinlauncher.exe"
    log("Step 1: 启动同花顺...")
    if os.path.exists(hp):
        subprocess.Popen(hp)
        log("等待15秒登录..."); time.sleep(5)
    else:
        log("未找到 " + hp); input("手动启动后按 Enter...")

    log("Step 2: 确认同花顺窗口并计算变换矩阵...")
    hwnd = user32.FindWindowW(None, "同花顺")
    if not hwnd: hwnd = find_window("同花顺")
    if not hwnd:
        log("未找到同花顺窗口，请手动聚焦窗口后按 Enter...")
        input()
        hwnd = find_window("同花顺")
        if not hwnd:
            log("依然未找到窗口，退出。")
            return None, None, None

    current_pts = get_current_base_points(hwnd)
    params = calculate_transform_matrix(current_pts)
    log(f"  窗口就绪，当前基点: {current_pts.tolist()}")

    # 计算所有控件当前坐标（不回写全局字典，避免循环污染）
    pos = {}
    for name, base_pt in CONTROLS.items():
        pos[name] = transform_point(params, base_pt)
    # 年月日基准坐标也变换后存入 pos，供 select_date 内部按需使用
    pos["_year_coords"]  = {y: transform_point(params, c) for y, c in YEAR_COORDS.items()}
    pos["_month_coords"] = {m: transform_point(params, c) for m, c in MONTH_COORDS.items()}
    pos["_day_x"]        = {dow: transform_point(params, (x, 0))[0] for dow, x in DAY_X.items()}
    pos["_week_y"]       = [transform_point(params, (0, y))[1] for y in WEEK_Y]

    log("Step 3: 搜索涨停分析...")
    click_left(pos["search"][0], pos["search"][1], 0.5)
    time.sleep(1)
    if not paste_text("ZTFX"):
        log(" 剪贴板失败，逐键输入")
        user32.keybd_event(0x10, 0, KD, 0)
        user32.keybd_event(0x10, 0, KU, 0)
        for ch in "ZTFX":
            press_key(ord(ch.upper()))
            time.sleep(0.05)
    time.sleep(1)
    send_enter()
    time.sleep(1)

    return hwnd, pos, params


def export_one_date(hwnd, pos, params, target_date_str):
    """
    在已打开的同花顺窗口中，导出指定日期的数据。
    复用 hwnd / pos，只重复：选日期 → 滚动 → 级联菜单 → 弹窗导出。
    """
    from datetime import date as dt_date
    global EXPORT_FILE, TODAY

    try:
        target_date = dt_date.fromisoformat(target_date_str)
    except Exception:
        log(f"日期格式错误: {target_date_str}")
        return False

    TODAY = target_date_str
    EXPORT_FILE = EXPORT_DIR / (TODAY + "_ztTable.xls")
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    log(f"===== 导出 {target_date_str} =====")

    # 确保窗口在前台
    try:
        user32.SetForegroundWindow(hwnd)
    except Exception:
        pass
    time.sleep(0.5)

    # Step A: 选择日期
    log("Step A: 选择日期...")
    if not select_date(hwnd, pos, target_date):
        log(f"日期选择失败：{target_date_str}，跳过")
        return False

    # Step B: 数据滚动加载
    log("Step B: 数据滚动加载...")
    scroll_and_load(pos, max_scrolls=600, load_time=10)
    time.sleep(2)

    # Step C: 级联菜单
    log("Step C: 级联菜单...")
    click_right(pos["right_click"][0], pos["right_click"][1])
    hover(pos["list"][0], pos["list"][1])
    time.sleep(0.8)

    export_btn_pos = match_template_in_window(hwnd, "export")
    if not export_btn_pos:
        log("未识别右键菜单【导出】按钮，跳过该日期")
        return False
    hover(*export_btn_pos, delay=0.8)

    export_all_btn_pos = match_template_in_window(hwnd, "export_all")
    if not export_all_btn_pos:
        log("未识别右键菜单【导出全部】按钮，跳过该日期")
        return False
    click_left(*export_all_btn_pos, delay=2)

    # Step D: 弹窗导出
    log("Step D: 弹窗导出...")
    time.sleep(2)
    log(" 路径: " + str(EXPORT_FILE))
    click_left(pos["path_input"][0], pos["path_input"][1], 0.5)
    time.sleep(0.3)
    ctrl_a()
    time.sleep(0.2)
    type_path(str(EXPORT_FILE))
    time.sleep(0.5)

    log(" 下一步1..."); click_left(pos["next_btn"][0], pos["next_btn"][1], 1.5)
    log(" 下一步2..."); click_left(pos["next_btn"][0], pos["next_btn"][1], 1.5)
    time.sleep(1.5)
    log(" 完成...");   click_left(pos["next_btn"][0], pos["next_btn"][1], 3)

    if EXPORT_FILE.exists():
        log(f"成功: {EXPORT_FILE}")
        return True
    else:
        log(f"未找到导出文件: {EXPORT_FILE}")
        return False


def batch_export(date_list):
    """
    批量导出多个日期：启动一次同花顺，循环导出每个日期。
    date_list: ["2025-06-18", "2025-06-19", ...]
    """
    if not date_list:
        log("无待导出日期")
        return

    hwnd, pos, params = init_session()
    if not hwnd:
        log("初始化失败，批量导出终止")
        return

    success_dates = []
    fail_dates = []
    for idx, ds in enumerate(date_list, 1):
        log(f"\n========== [{idx}/{len(date_list)}] 开始导出 {ds} ==========")
        try:
            ok = export_one_date(hwnd, pos, params, ds)
            (success_dates if ok else fail_dates).append(ds)
        except Exception as e:
            log(f"导出 {ds} 异常: {repr(e)}")
            fail_dates.append(ds)
        # 日期之间留一点缓冲，让界面回到列表状态
        time.sleep(2)

    log(f"\n===== 批量导出完成 =====")
    log(f"成功 {len(success_dates)} 个: {success_dates}")
    log(f"失败 {len(fail_dates)} 个: {fail_dates}")

def main():
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    log("===== 同花顺涨停导出 (多点自适应版) =====")

    hp = r"D:\同花顺软件\同花顺\hexinlauncher.exe"
    log("Step 1/7: 启动同花顺...")
    if os.path.exists(hp):
        subprocess.Popen(hp)
        log("等待15秒登录..."); time.sleep(5)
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

    current_pts = get_current_base_points(hwnd)
    params = calculate_transform_matrix(current_pts)
    log(f"  窗口就绪，当前基点: {current_pts.tolist()}")

    pos = {}
    for name, base_pt in CONTROLS.items():
        pos[name] = transform_point(params, base_pt)
        log(f"  [{name}] 动态计算坐标: {pos[name]}")

    log("Step 3/7: 搜索涨停分析...")
    click_left(pos["search"][0], pos["search"][1], 0.5)
    time.sleep(2)
    if not paste_text("ZTFX"):
        log(" 剪贴板失败，逐键输入")
        user32.keybd_event(0x10, 0, KD, 0)
        user32.keybd_event(0x10, 0, KU, 0)
        for ch in "ZTFX":
            press_key(ord(ch.upper()))
            time.sleep(0.05)
    time.sleep(1)
    send_enter()

    log("Step 4/7: 数据滚动加载...")
    scroll_and_load(pos, max_scrolls=600, load_time=10)
    time.sleep(10)
    log("Step 5/7: 级联菜单...")
    click_right(pos["right_click"][0], pos["right_click"][1])
    hover(pos["list"][0], pos["list"][1])
    time.sleep(0.8)

    export_btn_pos = match_template_in_window(hwnd, "export")
    if not export_btn_pos:
        log("未识别右键菜单【导出】按钮，流程终止")
        return
    hover(*export_btn_pos, delay=0.8)

    export_all_btn_pos = match_template_in_window(hwnd, "export_all")
    if not export_all_btn_pos:
        log("未识别右键菜单【导出全部】按钮，流程终止")
        return
    click_left(*export_all_btn_pos, delay=2)

    log("Step 6/7: 弹窗...")
    time.sleep(4)
    log(" 路径: " + str(EXPORT_FILE))
    click_left(pos["path_input"][0], pos["path_input"][1], 0.5)
    time.sleep(0.3)
    ctrl_a()
    time.sleep(0.2)
    type_path(str(EXPORT_FILE))
    time.sleep(0.5)

    log(" 下一步1...");
    click_left(pos["next_btn"][0], pos["next_btn"][1], 1.5)
    log(" 下一步2...");
    click_left(pos["next_btn"][0], pos["next_btn"][1], 1.5)
    time.sleep(1.5)
    log(" 完成...");
    click_left(pos["next_btn"][0], pos["next_btn"][1], 3)

    if EXPORT_FILE.exists(): log("成功: " + str(EXPORT_FILE))
    else: log("未找到导出文件"); input()

    log("Step 7/7: after_market.py...")
    subprocess.run([sys.executable, str(SD / "after_market.py")], cwd=str(RD))
    log("===== 完成 =====")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--batch":
        # 批量模式：python export_thsz.py --batch 2025-06-18 2025-06-19 ...
        date_list = [d.strip() for d in sys.argv[2:] if d.strip()]
        from datetime import date
        valid = []
        for d in date_list:
            try:
                date.fromisoformat(d); valid.append(d)
            except ValueError:
                log(f"跳过无效日期: {d}")
        try:
            batch_export(valid)
        except Exception as e:
            log(f"批量导出异常: {str(e)}")
            traceback.print_exc()
    elif len(sys.argv) > 1 and sys.argv[1]:
        # 单日期模式（保留原逻辑）
        target = sys.argv[1].strip()
        try:
            from datetime import date
            date.fromisoformat(target)
            main_with_date(target)
        except ValueError as e:
            log(f"无效日期参数: {target}, 错误信息:{str(e)}")
        except Exception as e:
            log(f"执行date_test异常:{str(e)}")
    else:
        try:
            main()
        except Exception as e:
            log("错误: " + str(e))
            traceback.print_exc()
            input("按 Enter 退出...")
