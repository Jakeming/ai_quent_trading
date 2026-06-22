""" AI 平台处理器基类 — Template Method 模式 """
from abc import ABC, abstractmethod
from typing import Optional
from dataclasses import dataclass
from selenium.webdriver.common.by import By

@dataclass
class HandlerResult:
    platform: str
    success: bool
    opinion: Optional[object] = None
    error: str = ""
    raw_text: str = ""

class BaseHandler(ABC):
    def __init__(self, config):
        self.config = config
        self.name = config.name
        self.display_name = config.display_name
        # 从 name 推断 platform_type，用于 _is_response_finished 按钮状态检测
        name_to_type = {"deepseek":"deepseek", "kimi":"kimi", "tongyi":"qwen",
                        "yiyan":"wenxin", "doubao":"doubao"}
        self.platform_type = name_to_type.get(self.name)

    @abstractmethod
    def input_text(self, driver, prompt) -> bool:
        ...

    @abstractmethod
    def submit(self, driver) -> bool:
        ...

    @abstractmethod
    def get_response(self, driver, timeout=60) -> str:
        ...

    # ================== 回复结束状态检测（依据实际 HTML） ==================
    def _is_response_finished(self, driver):
        """检测 AI 是否回复结束。True=已完成, False=仍在生成"""
        if not self.platform_type:
            return False

        try:
            # ---------- Kimi ----------
            # 输入:  send-button-container
            # 生成中: send-button-container disabled stop
            # 完成:   send-button-container disabled
            if self.platform_type == 'kimi':
                elem = driver.find_element(By.CSS_SELECTOR, 'div.send-button-container')
                class_name = elem.get_attribute('class') or ''
                if 'disabled' not in class_name:
                    return True   # 无 disabled → 可发送 → 无回答在进行
                # 有 disabled → 区分生成中还是已完成
                return 'stop' not in class_name  # stop存在=生成中, 无stop=已完成

            # ---------- 通义千问 ----------
            # 输入:  button[aria-label="发送消息"] → 存在即可，不关心disabled
            # 生成中: button变 aria-label="停止回答" → 此选择器匹配不到 → 异常 → False
            # 完成:  button[aria-label="发送消息"] → 存在 → True
            elif self.platform_type == 'qwen':
                driver.find_element(By.CSS_SELECTOR, 'button[aria-label="发送消息"]')
                return True

            # ---------- DeepSeek ----------
            # 输入:   ds-button (无disabled类)
            # 生成中: ds-button (图标变方块, 但类不变)
            # 完成:   ds-button ds-button--disabled (添加disabled类)
            elif self.platform_type == 'deepseek':
                elem = driver.find_element(By.CSS_SELECTOR, 'div.ds-button')
                class_name = elem.get_attribute('class') or ''
                return 'ds-button--disabled' in class_name

            # ---------- 豆包 ----------
            # 输入:  button#flow-end-msg-send data-disabled="false"
            # 生成中: button#flow-end-msg-send data-disabled="true" disabled=""
            # 完成:  button#flow-end-msg-send 从DOM移除 → 异常
            elif self.platform_type == 'doubao':
                try:
                    elem = driver.find_element(By.CSS_SELECTOR, 'button#flow-end-msg-send')
                    disabled_attr = elem.get_attribute('data-disabled')
                    return disabled_attr == 'false'
                except:
                    return True  # 按钮不存在 = 回答完成

            # ---------- 文心一言 ----------
            # 输入:  div.btnContainer__sFTJytvZ (可见)
            # 生成中: div.btnContainer__sFTJytvZ style="display:none"
            # 完成:  div.btnContainer__sFTJytvZ style="" (可见)
            elif self.platform_type == 'wenxin':
                elem = driver.find_element(By.CSS_SELECTOR, 'div.btnContainer__sFTJytvZ')
                style = elem.get_attribute('style') or ''
                return 'display: none' not in style

        except Exception:
            return False

        return False
        return False

    # =======================================================

    def validate_response(self, text):
        if not text or len(text.strip()) < 50:
            return False
        # 更精确的异常检测：要求关键词出现在特定异常语境中
        lower_text = text[:500].lower()
        error_patterns = [
            ("验证", ["请完成", "需要", "进行", "图片", "拖动", "拼图", "安全"]),
            ("captcha", ["please complete", "verify", "verification", "required"]),
            ("安全验证", []),
            ("请求失败", []),
            ("系统繁忙", []),
        ]
        for keyword, contexts in error_patterns:
            if keyword in lower_text:
                # 如果没有指定上下文，直接判定为异常
                if not contexts:
                    return False
                # 检查是否出现在异常语境中
                for ctx in contexts:
                    if ctx in lower_text:
                        return False
        return True

    @staticmethod
    def _check_login_state(driver, config) -> bool:
        """ 检查登录状态。 返回 True 表示需要登录，False 表示已登录或无需登录。 """
        try:
            # ---------- 1. 优先检测明确的“已登录”标志 ----------
            logged_in_indicators = [
                ".user-avatar", ".avatar", "[data-testid='user-avatar']", ".user-name",
                ".nickname", ".username", "img[alt*='avatar']", "img[src*='avatar']",
                ".user-info", ".profile-icon", ".logged-in",
                # 以下为从提供的HTML中观察到的具体类名
                "._9d8da05", # DeepSeek 用户名（如“嘻嘻”）
                ".userNickname__oha5tbKm", # 文心一言 用户名
                ".font-600", # 千问 用户名（类名含 font-600）
                ".user-name", # 豆包、Kimi 用户名
                ".userinfo", 
                ".sidebar-user", 
                ".user-avatar-container", 
                ".botHeaderUserImgLeft", 
            ]
            for sel in logged_in_indicators:
                try:
                    el = driver.find_element(By.CSS_SELECTOR, sel)
                    if el.is_displayed():
                        return False # 已登录
                except:
                    pass

            # ---------- 2. 检测登录按钮（只检测可见且可点击的） ----------
            login_texts = ["登录", "Sign In", "Log In", "Login", "登录/注册"]
            xpath_conditions = " or ".join([f"contains(text(),'{t}')" for t in login_texts])
            try:
                login_btns = driver.find_elements(By.XPATH, f"//button[{xpath_conditions}] | //a[{xpath_conditions}]")
                for btn in login_btns:
                    if btn.is_displayed() and btn.is_enabled():
                        return True
            except:
                pass

            # ---------- 3. 检测登录弹窗/模态框 ----------
            login_modal_selectors = [
                ".login-modal", ".auth-modal", ".signin-modal", "[role='dialog']",
                ".ant-modal", ".ds-sign-in-form-wrapper", ".login-container", 
                ".signin-container", ".auth-wrapper", ".passMod_dialog-wrapper",
            ]
            for sel in login_modal_selectors:
                try:
                    modal = driver.find_element(By.CSS_SELECTOR, sel)
                    if modal.is_displayed():
                        return True
                except:
                    pass

            # ---------- 4. 检测密码输入框（传统登录页） ----------
            try:
                pwd_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='password']")
                for inp in pwd_inputs:
                    if inp.is_displayed():
                        return True
            except:
                pass

            # ---------- 5. 检测 URL 中的登录关键词（辅助） ----------
            url = driver.current_url.lower()
            login_keywords = ["login", "signin", "auth", "passport", "oauth", "sso", "log_in"]
            if any(kw in url for kw in login_keywords):
                try:
                    el = driver.find_element(By.CSS_SELECTOR, config.prompt_selector)
                    if el.is_displayed() and el.is_enabled():
                        return False
                except:
                    pass
                return True

            # ---------- 6. 兜底：若输入框不可用，则可能需登录 ----------
            try:
                el = driver.find_element(By.CSS_SELECTOR, config.prompt_selector)
                if el.is_displayed() and el.is_enabled():
                    return False
            except:
                pass
                
            return False # 保守处理：如果什么都检测不到，假设已登录以避免阻塞
            
        except Exception as e:
            print(f" [WARN] 登录检测异常: {e}")
            return False

    def _wait_login_loop(self, driver) -> bool:
        """登录等待循环，最多 180 秒"""
        import time as _time
        print("\n [!!!!] " + self.display_name + " 需要登录")
        print(" 请在浏览器中完成登录")
        print(" 平台: " + self.display_name + " | " + self.config.url)
        print(" 系统将等待 180 秒，每 5 秒检测一次...")
        waited = 0
        step = 5
        while waited < 180:
            _time.sleep(step)
            waited += step
            if not self._check_login_state(driver, self.config):
                print(" [OK] " + self.display_name + " 登录成功 (" + str(waited) + "s)")
                return True
            if waited % 20 == 0:
                print(" [等待] " + self.display_name + " 已等 " + str(waited) + " 秒...")
        print(" [SKIP] " + self.display_name + " 登录超时 180s")
        return False

    def execute(self, driver, prompt, timeout=90):
        from ai.decision_maker import AiOpinion, extract_suggestion_from_text
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.common.by import By
        import time as _time

        _time.sleep(5)
        try:
            el = WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, self.config.prompt_selector)))
        except Exception:
            el = None

        if el is None or self._check_login_state(driver, self.config):
            print(" [检测] " + self.display_name + " 未登录，进入等待...")
            if not self._wait_login_loop(driver):
                return HandlerResult(self.name, False, error="登录超时")
            try:
                el = driver.find_element(By.CSS_SELECTOR, self.config.prompt_selector)
            except Exception:
                return HandlerResult(self.name, False, error="登录后找不到输入框")
        else:
            print(" [检测] " + self.display_name + " 已登录，直接开始分析")

        self._input_el = el
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'}); arguments[0].click();", el)
        except Exception:
            try:
                el.click()
            except Exception as e:
                return HandlerResult(self.name, False, error="点击输入框失败: " + str(e))

        if not self.input_text(driver, prompt):
            return HandlerResult(self.name, False, error="输入失败")

        if not self.submit(driver):
            try:
                body = driver.find_element(By.TAG_NAME, "body").text.lower()
                captcha_kw = ["请完成验证", "图片验证", "安全验证", "拖动滑块", "验证码",
                              "请选择所有符合", "拖拽到这里", "vc-captcha", "vc_captcha"]
                if any(kw in body for kw in captcha_kw):
                    print("\n [验证码] " + self.display_name + " 提交时遇到验证码")
                    print(" 请在浏览器中手动完成验证，系统将等待 60 秒...")
                    captcha_solved = False
                    for _ in range(30):
                        _time.sleep(2)
                        try:
                            body2 = driver.find_element(By.TAG_NAME, "body").text.lower()
                            if not any(kw in body2 for kw in captcha_kw):
                                print(" [OK] " + self.display_name + " 验证码已处理，等待AI回复...")
                                captcha_solved = True
                                break
                        except:
                            pass
                    if not captcha_solved:
                        print(" [SKIP] " + self.display_name + " 验证码超时")
                        return HandlerResult(self.name, False, error="验证码超时")
                    # 验证码已解决，不重新提交（prompt已发出），直接继续等待回复
                else:
                    # submit() 返回 False 但按钮可能已点击，继续等待回复
                    print(" [继续] " + self.display_name + " submit()未确认，继续等待回复...")
            except:
                print(" [继续] " + self.display_name + " submit()异常，继续等待回复...")

        text = self.get_response(driver, timeout)
        if text is None:
            return HandlerResult(self.name, False, error="无回复")

        if not self.validate_response(text):
            return HandlerResult(self.name, False, error="回复异常", raw_text=text[:500])

        op = AiOpinion(
            platform=self.name,
            stock_code="",
            suggestion=extract_suggestion_from_text(text),
            score=0,
            reason=text,
            raw_response=text
        )
        return HandlerResult(self.name, True, opinion=op, raw_text=text)


    def _get_response_with_captcha_check(self, driver, timeout=90):
        """等待 AI 回复：按钮状态检测优先，DOM 稳定性兜底"""
        import time as _time
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.common.exceptions import StaleElementReferenceException

        try:
            resp_el = WebDriverWait(driver, self.config.wait_seconds).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, self.config.response_selector)))
        except Exception:
            resp_el = None
            captcha_kw = ["请完成验证", "图片验证", "安全验证", "拖动滑块", "验证码",
                          "请选择所有符合", "拖拽到这里", "vc-captcha", "vc_captcha"]
            try:
                body = driver.find_element(By.TAG_NAME, "body").text.lower()
                if any(kw in body for kw in captcha_kw):
                    print("[验证码] " + self.display_name + " 遇到验证码/图片检测")
                    print(" 请在浏览器中手动完成验证...")
                    for _ in range(30):
                        _time.sleep(2)
                        try:
                            resp_el = WebDriverWait(driver, 3).until(
                                EC.presence_of_element_located((By.CSS_SELECTOR, self.config.response_selector)))
                            if resp_el is not None:
                                break
                        except Exception:
                            pass
                    else:
                        print(" [SKIP] " + self.display_name + " 验证码超时")
                        return None
            except Exception:
                pass

        if resp_el is None:
            print(" [等待] " + self.display_name + " response元素未出现，进入轮询等待...")

        # 合并所有段落元素（千问的回复分布在多个 .qk-md-paragraph 中）
        if resp_el is not None:
            try:
                all_els = driver.find_elements(By.CSS_SELECTOR, self.config.response_selector)
                if len(all_els) > 1:
                    combined = " ".join([el.text.strip() for el in all_els if el.text.strip()])
                    if len(combined) > len(resp_el.text.strip()):
                        class CombinedText:
                            def __init__(self, txt):
                                self._txt = txt
                            def get_attribute(self, name): return ""
                            @property
                            def text(self): return self._txt
                        resp_el = CombinedText(combined)
                        print(" [OK] " + self.display_name + " 合并 " + str(len(all_els)) + " 个段落 (" + str(len(combined)) + " 字符)")
            except:
                pass

        MIN_LENGTH = 80

        if self._is_response_finished(driver):
            try:
                text = resp_el.text.strip()
                if len(text) >= MIN_LENGTH:
                    _time.sleep(5)
                    vtext = resp_el.text.strip()
                    if len(vtext) >= len(text):
                        print(" [OK] " + self.display_name + " 初始+等待5秒：回复完成 (" + str(len(vtext)) + " 字符)")
                        return vtext
            except:
                pass

        _time.sleep(3)
        last_html = ""
        stable_count = 0
        MIN_STABLE = 4

        for i in range(timeout // 2):
            _time.sleep(2)

            if resp_el is None:
                try:
                    els = driver.find_elements(By.CSS_SELECTOR, self.config.response_selector)
                    if els:
                        # 优先用最后一个元素（最新回复），不够长再合并全部
                        last = els[-1].text.strip()
                        if len(last) >= 80:
                            resp_el = els[-1]
                            print(" [OK] " + self.display_name + " 取末元素(" + str(len(last)) + "字符)")
                        else:
                            # 合并全部（千问回复分布在多个段落中）
                            all_text = chr(10).join([e.text.strip() for e in els if e.text.strip()])
                            if len(all_text) > len(last):
                                class W:
                                    def __init__(s, t): s._t = t
                                    def get_attribute(s, n): return ""
                                    @property
                                    def text(s): return s._t
                                resp_el = W(all_text)
                                print(" [OK] " + self.display_name + " 合并" + str(len(els)) + "段(" + str(len(all_text)) + "字符)")
                            else:
                                resp_el = els[-1]
                except:
                    pass
                if resp_el is None:
                    if self._is_response_finished(driver):
                        print(" [等待] " + self.display_name + " 按钮已完成但无response元素，继续等待...")
                    continue

            if self._is_response_finished(driver):
                _time.sleep(5)
                try:
                    current_text = resp_el.text.strip()
                    if len(current_text) >= MIN_LENGTH:
                        print(" [OK] " + self.display_name + " 按钮+等待5秒：回复完成 (" + str(len(current_text)) + " 字符)")
                        return current_text
                    print(" [DBG] " + self.display_name + " 按钮完成但文本仅" + str(len(current_text)) + "字，重新查找元素")
                    try:
                        els = driver.find_elements(By.CSS_SELECTOR, self.config.response_selector)
                        if els:
                            parts = [e.text.strip() for e in els if e.text.strip()]
                            combined = chr(10).join(parts)
                            if len(combined) >= MIN_LENGTH or len(combined) > len(current_text):
                                class W:
                                    def __init__(s, t): s._t = t
                                    def get_attribute(s, n): return ''
                                    @property
                                    def text(s): return s._t
                                resp_el = W(combined)
                                print(" [OK] " + self.display_name + " 重合并" + str(len(parts)) + "段(" + str(len(combined)) + "字符)")
                                if len(combined) >= MIN_LENGTH:
                                    return combined
                    except:
                        pass
                    continue
                except:
                    pass
            else:
                stable_count = 0
                last_html = ""

            try:
                current_html = resp_el.get_attribute("outerHTML")
                current_text = resp_el.text.strip()
            except StaleElementReferenceException:
                try:
                    resp_el = driver.find_element(By.CSS_SELECTOR, self.config.response_selector)
                    current_html = resp_el.get_attribute("outerHTML")
                    current_text = resp_el.text.strip()
                    last_html = ""
                    stable_count = 0
                    continue
                except Exception:
                    continue
            except Exception:
                try:
                    resp_el = driver.find_element(By.CSS_SELECTOR, self.config.response_selector)

                    current_html = resp_el.get_attribute("outerHTML")
                    current_text = resp_el.text.strip()
                except Exception:
                    continue

            if len(current_text) < MIN_LENGTH:
                last_html = current_html
                stable_count = 0
                continue

            if current_html == last_html:
                stable_count += 1
                if stable_count >= MIN_STABLE:
                    print(f" [OK] {self.display_name} DOM稳定({len(current_text)}字符)")
                    return current_text
            else:
                stable_count = 0
            last_html = current_html

        try:
            final = resp_el.text.strip()
            if len(final) >= MIN_LENGTH:
                print(f" [超时] {self.display_name} 超时({len(final)}字符)")
                return final
        except:
            pass
        return None