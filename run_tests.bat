@echo off
chcp 65001 >nul
echo ========================================
echo  AI 量化交易系统 · 一键全量测试
echo ========================================

set PASS=0
set FAIL=0

echo.
echo [1/5] 全链路模拟测试
echo ----------------------------------------
python scripts\simulation_test.py
if %errorlevel% equ 0 (set /a PASS+=1) else (set /a FAIL+=1)

echo.
echo [2/5] AI 聚合逻辑测试
echo ----------------------------------------
python scripts\test_ai_aggregation.py
if %errorlevel% equ 0 (set /a PASS+=1) else (set /a FAIL+=1)

echo.
echo [3/5] 数据源诊断
echo ----------------------------------------
python scripts\diagnose_data_source.py
if %errorlevel% equ 0 (set /a PASS+=1) else (set /a FAIL+=1)

echo.
echo [4/5] 分钟线数据测试
echo ----------------------------------------
python scripts\test_minute_data.py
if %errorlevel% equ 0 (set /a PASS+=1) else (set /a FAIL+=1)

echo.
echo [5/5] 回测引擎测试
echo ----------------------------------------
python scripts\test_backtest.py
if %errorlevel% equ 0 (set /a PASS+=1) else (set /a FAIL+=1)

echo.
echo ========================================
echo  测试结果: %PASS%/%PASS%+%FAIL% 通过
echo ========================================
if %FAIL% gtr 0 (
    echo  ⚠ %FAIL% 个测试失败，请检查上方日志
) else (
    echo  ✅ 全部通过
)
echo ========================================

pause
