# AI 量化交易系统 — 已知 Bug 清单

> 提交时间: 2026-06-20
> 以下为当前版本 `analyze_stock()` 聚合模式的已知问题，
> 新版本 `ai_platform_independent.py` 逐一修复。

---

## P0 — 阻塞级

### 1. Edit/Write 工具截断文件
- **文件**: 所有大文件（index.html, base.py, server.py 等）
- **现象**: 每次用 Edit/Write 工具修改后，文件末尾被截断，丢失若干行代码
- **根因**: 工具对大文件（>15KB）写入不完整
- **影响**: 频繁导致 Python 语法错误、JS 中断

---

## P1 — 严重

### 2. Kimi 输入提示词异常
- **文件**: `ai/handlers/textarea.py` 或 `ai/handlers/contenteditable.py`
- **现象**: Kimi 平台输入提示词后无法提交或提交后无回复
- **根因**: Kimi 使用 contenteditable 编辑器，JS 事件触发可能与 React 框架冲突

### 3. AI 回复检测异常
- **文件**: `ai/handlers/base.py` `_is_response_finished()`
- **现象**: 按钮状态检测返回 True 过早，文本未完全生成即被读取
- **根因**: 
  - 豆包回复完成后 `button#flow-end-msg-send` 从 DOM 移除，`except` 返回 False
  - Kimi 回复完成后仍有 `disabled` 类名，误判为未完成
  - DeepSeek 在生成中按钮图标变化但类名不变，无法区分生成中与空闲状态

### 4. 数据清理异常
- **文件**: `ai/decision_maker.py` `parse_json_from_response()`
- **现象**: AI 返回的 JSON 混入行号/前缀文本，解析失败导致 detail 为空
- **根因**: Regex 清洗行号逻辑复杂，不同 AI 平台返回格式不一致

### 5. 前端显示数据异常
- **文件**: `ui/index.html` `renderAI()`
- **现象**: AI 标签页空白（JS 变量重复声明 `var ov`）；建议显示错误（"不推荐"显示为"推荐"）
- **根因**: 
  - `var ov` 与 `const ov` 重复声明报错
  - `extract_suggestion_from_text('不推荐')` 先匹配 "推荐" 返回错误建议

---

## P2 — 功能性

### 6. 并行线程资源消耗大
- **文件**: `ui/api_ai.py` `analyze_stock()`
- **现象**: 5 个 Chrome 进程同时运行约 2-3GB 内存
- **根因**: 每只股票同时启动 5 个浏览器线程

### 7. response_selector 匹配错误元素
- **文件**: `execution/browser_agent.py`
- **现象**: 豆包、通义千问的选择器匹配到用户输入框而非 AI 回复
- **根因**: 通配选择器如 `[class*='content']` 在登录页也能匹配

### 8. DB 写入后不回读验证
- **文件**: `ui/api_ai.py` `analyze_platform()`
- **现象**: 数据写入失败但返回成功
- **根因**: 缺少写入后的回读校验（已部分修复）

---

## P3 — 优化

### 9. 前端无意义的轮询
- **文件**: `ui/index.html`
- **现象**: 每 5 秒轮询 `/api/ai-auto-status`，但数据已存 DB
- **根因**: 遗留代码未清理

### 10. 单元测试覆盖率低
- **文件**: `tests/test_modules.py`
- **现象**: 12 个测试不覆盖 handler/database/server
