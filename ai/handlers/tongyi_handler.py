"""
通义千问 — 独立处理器
"""
import time
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.common.exceptions import StaleElementReferenceException
from .base import BaseHandler


class TongyiHandler(BaseHandler):

    def input_text(self, driver, prompt) -> bool:
        el = self._input_el
        try:
            # 千问使用 Slate.js 编辑器，需要触发 Slate 的内部事件
            driver.execute_script("""
                var el=arguments[0],txt=arguments[1];
                el.focus();
                // 清空并设置内容
                el.innerHTML = '<div><br></div>' + txt;
                // 触发 Slate.js 监听的 input 事件
                var evt = new Event('input', {bubbles:true, cancelable:true});
                el.dispatchEvent(evt);
                // 触发 compositionend 事件让 Slate 确认输入完成
                var compEnd = new CompositionEvent('compositionend', {bubbles:true, data:txt});
                el.dispatchEvent(compEnd);
                return true;
            """, el, prompt)
            return True
        except:
            try: el.send_keys(prompt); return True
            except: return False

    def submit(self, driver) -> bool:
        # 先回车尝试
        try:
            self._input_el.send_keys(Keys.RETURN)
            return True
        except:
            pass
        # 强制点击提交按钮（即使 disabled 也强制触发）
        for sel in [s.strip() for s in self.config.submit_selector.split(",") if s.strip()]:
            try:
                btn = driver.find_element(By.CSS_SELECTOR, sel)
                if btn.is_displayed():
                    # 用 JS 强制移除 disabled 并点击
                    driver.execute_script("""
                        var btn = arguments[0];
                        btn.removeAttribute('disabled');
                        btn.classList.remove('cursor-not-allowed');
                        btn.click();
                    """, btn)
                    return True
            except:
                continue
        return False

    def get_response(self, driver, timeout=60) -> str:
        """通义千问独立回复等待：按钮状态 + DOM 稳定性"""
        import time as _time
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.common.exceptions import StaleElementReferenceException

        try:
            resp_el = WebDriverWait(driver, self.config.wait_seconds).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, self.config.response_selector)))
        except Exception:
            resp_el = None

        if resp_el is None:
            # 尝试合并所有段落元素
            try:
                els = driver.find_elements(By.CSS_SELECTOR, self.config.response_selector)
                if els:
                    txt = "\n".join([e.text.strip() for e in els if e.text.strip()])
                    if len(txt) >= 80:
                        return txt
            except:
                pass
            return None

        MIN_LENGTH = 80

        if self._is_response_finished(driver):
            _time.sleep(5)
            try:
                txt = resp_el.text.strip()
                if len(txt) >= MIN_LENGTH:
                    return txt
            except:
                pass

        _time.sleep(3)
        last_html = ""
        stable_count = 0
        MIN_STABLE = 4

        for i in range(timeout // 2):
            _time.sleep(2)

            if self._is_response_finished(driver):
                _time.sleep(5)
                try:
                    cur = resp_el.text.strip()
                    if len(cur) >= MIN_LENGTH:
                        print(f" [OK] {self.display_name} 按钮完成({len(cur)}字符)")
                        return cur
                except:
                    pass

            # DOM 稳定性
            try:
                current_html = resp_el.get_attribute("outerHTML")
                current_text = resp_el.text.strip()
            except StaleElementReferenceException:
                try:
                    resp_el = driver.find_element(By.CSS_SELECTOR, self.config.response_selector)
                    current_html = resp_el.get_attribute("outerHTML")
                    current_text = resp_el.text.strip()
                    last_html = ""; stable_count = 0
                    continue
                except: continue
            except:
                try:
                    resp_el = driver.find_element(By.CSS_SELECTOR, self.config.response_selector)
                    current_html = resp_el.get_attribute("outerHTML")
                    current_text = resp_el.text.strip()
                except: continue

            if len(current_text) < MIN_LENGTH:
                last_html = current_html; stable_count = 0
                continue

            if current_html == last_html:
                stable_count += 1
                if stable_count >= MIN_STABLE:
                    print(f" [OK] {self.display_name} DOM稳定({len(current_text)}字符)")
                    return current_text
            else:
                stable_count = 0
            last_html