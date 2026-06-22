"""
文心一言 — 独立处理器
"""
import time
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import StaleElementReferenceException
from .base import BaseHandler


class YiyanHandler(BaseHandler):

    def input_text(self, driver, prompt) -> bool:
        el = self._input_el
        try:
            driver.execute_script("""
                var el=arguments[0],txt=arguments[1];
                el.focus(); el.click();
                while (el.firstChild) el.removeChild(el.firstChild);
                el.innerText = txt;
                el.dispatchEvent(new FocusEvent('focus',{bubbles:true}));
                el.dispatchEvent(new InputEvent('beforeinput',{bubbles:true,data:txt,inputType:'insertText'}));
                el.dispatchEvent(new InputEvent('input',{bubbles:true,data:txt,inputType:'insertText'}));
                el.dispatchEvent(new Event('change',{bubbles:true}));
            """, el, prompt)
            time.sleep(0.3)
            actual = driver.execute_script("return arguments[0].innerText||arguments[0].textContent;", el)
            if prompt.strip() not in actual:
                el.clear(); el.send_keys(prompt)
            return True
        except Exception as e:
            try:
                driver.execute_script("navigator.clipboard.writeText(arguments[0])", prompt)
                el.click()
                ActionChains(driver).key_down("").send_keys("v").key_up("").perform()
                return True
            except:
                try: el.clear(); el.send_keys(prompt); return True
                except: return False

    def submit(self, driver) -> bool:
        try:
            self._input_el.send_keys("\n"); time.sleep(2)
            el = driver.find_element(By.CSS_SELECTOR, self.config.response_selector)
            if len(el.text) > 20: return True
        except: pass
        for sel in [s.strip() for s in self.config.submit_selector.split(",") if s.strip()]:
            try:
                btn = driver.find_element(By.CSS_SELECTOR, sel)
                if not btn.is_displayed() or not btn.is_enabled(): continue
                driver.execute_script("arguments[0].scrollIntoView({block:'center'});arguments[0].click();", btn)
                time.sleep(2)
                try:
                    el = driver.find_element(By.CSS_SELECTOR, self.config.response_selector)
                    if len(el.text) > 20: return True
                except: continue
            except: continue
        return False

    def get_response(self, driver, timeout=60) -> str:
        """文心一言独立回复等待"""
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
            try:
                els = driver.find_elements(By.CSS_SELECTOR, self.config.response_selector)
                if els:
                    txt = "\n".join([e.text.strip() for e in els if e.text.strip()])
                    if len(txt) >= 80: return txt
            except: pass
            return None

        MIN_LENGTH = 80

        if self._is_response_finished(driver):
            _time.sleep(5)
            try:
                txt = resp_el.text.strip()
                if len(txt) >= MIN_LENGTH: return txt
            except: pass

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
                except: pass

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
            last_html = current_html

        try:
            final = resp_el.text.strip()
            if len(final) >= MIN_LENGTH:
                print(f" [超时] {self.display_name} 超时({len(final)}字符)")
                return final
        except: pass
        return None
