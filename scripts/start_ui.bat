@echo off
echo 启动 AI 量化交易系统 Web UI...
echo 浏览器将自动打开，按 Ctrl+C 停止服务器
start http://localhost:8080
python "%~dp0..\ui\server.py"
