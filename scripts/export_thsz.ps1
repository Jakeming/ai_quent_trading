<#
.SYNOPSIS
    同花顺涨停数据自动导出脚本
.DESCRIPTION
    自动化同花顺客户端：启动 -> 搜索涨停分析 -> 右键菜单悬停级联导出 -> 弹窗操作
    级联菜单：右键 -> 悬停"显示列表" -> 悬停"数据导出" -> 点击"导出所有数据"
    弹窗操作：设置路径 -> 2x下一步 -> 完成
.NOTES
    运行要求: Windows + 同花顺客户端
    运行方式: powershell -File scripts\export_thsz.ps1
    坐标基于 2560x1600 截图分析
#>

# ============ 坐标配置 ============
$config = @{
    # 同花顺安装路径（右键桌面图标 -> 属性 -> 目标）
    HexinPath = "C:\Users\cowork-3p\AppData\Local\Hexin\Hexin.exe"
    WindowTitle = "同花顺"

    # 右下角搜索框（白色输入区中心）
    SearchBox   = @(2242, 1563)
    # 第一只股票代码（右键触发位置）
    RightClickPos = @(80, 330)
    # 右键菜单 -> "显示列表"（悬停展开子菜单）
    MenuShowList = @(100, 375)
    # 子菜单 -> "数据导出"（悬停展开下一级）
    MenuDataExport = @(190, 395)
    # 子菜单 -> "导出所有数据"（点击执行导出）
    MenuExportAll = @(270, 420)
    # 导出弹窗 - 路径输入框
    FilePathInput = @(1391, 630)
    # "下一步" 按钮
    NextButton = @(1451, 1072)
    # "完成" 按钮
    FinishButton = @(1451, 1072)
    # 右上角日期图标（用于历史日期选择）
    DatePicker = @(1450, 110)
}

$exportDir = Join-Path $PSScriptRoot ".." "data" "thsz_export"
$today = Get-Date -Format "yyyy-MM-dd"
$exportFile = Join-Path $exportDir "${today}_ztTable.xls"
# ==================================

Add-Type -AssemblyName System.Windows.Forms
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Win32 {
    [DllImport("user32.dll")]
    public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")]
    public static extern void mouse_event(int dwFlags, int dx, int dy, int cButtons, int dwExtraInfo);
    [DllImport("user32.dll")]
    public static extern IntPtr FindWindow(string lpClassName, string lpWindowName);
    [DllImport("user32.dll")]
    public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")]
    public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
}
"@

function Log { param([string]$m, [string]$c="Cyan")
    Write-Host "$(Get-Date -Format 'HH:mm:ss') | $m" -ForegroundColor $c
}

function Sleep-ms { param([int]$ms) Start-Sleep -Milliseconds $ms }

function Move-Mouse {
    param([int]$x, [int]$y, [int]$delayMs = 400)
    [Win32]::SetCursorPos($x, $y) | Out-Null
    Sleep-ms $delayMs
}

function Click {
    param([int]$x, [int]$y, [string]$btn="Left", [int]$delayMs = 300)
    [Win32]::SetCursorPos($x, $y) | Out-Null
    Sleep-ms 80
    if ($btn -eq "Right") {
        [Win32]::mouse_event(0x0008, 0, 0, 0, 0)
        Sleep-ms 50
        [Win32]::mouse_event(0x0010, 0, 0, 0, 0)
    } else {
        [Win32]::mouse_event(0x0002, 0, 0, 0, 0)
        Sleep-ms 50
        [Win32]::mouse_event(0x0004, 0, 0, 0, 0)
    }
    Sleep-ms $delayMs
}

function Send-Keys {
    param([string]$k)
    [System.Windows.Forms.SendKeys]::SendWait($k)
    Sleep-ms 150
}

# ====== 开始执行 ======
Log "===== 同花顺涨停数据导出 =====" "Green"
New-Item -ItemType Directory -Force -Path $exportDir | Out-Null

# Step 1: 启动同花顺
Log "Step 1/6: 启动同花顺..."
if (Test-Path $config.HexinPath) {
    Start-Process $config.HexinPath
    Log "等待15秒登录..."
    Sleep-ms 15000
} else {
    Log "未找到同花顺，请手动启动后按 Enter..." "Yellow"
    Read-Host
}

# Step 2: 激活窗口
Log "Step 2/6: 激活窗口..."
$hwnd = [Win32]::FindWindow($null, $config.WindowTitle)
if ($hwnd -ne [IntPtr]::Zero) {
    [Win32]::ShowWindow($hwnd, 1) | Out-Null
    Sleep-ms 300
    [Win32]::SetForegroundWindow($hwnd) | Out-Null
    Sleep-ms 1000
    Log "窗口已激活"
} else {
    Log "未找到同花顺窗口，请手动切换到同花顺后按 Enter..." "Yellow"
    Read-Host
}

# Step 3: 搜索"涨停分析"
Log "Step 3/6: 右下角搜索 '涨停分析'..."
Click $config.SearchBox[0] $config.SearchBox[1] "Left" 500
Send-Keys "zhang ting fen xi"
Sleep-ms 800
Send-Keys "{ENTER}"
Log "等待页面加载..."
Sleep-ms 4000

# Step 4: 右键代码列 -> 级联菜单导出
Log "Step 4/6: 右键 -> 显示列表 -> 数据导出 -> 导出所有数据..."

# (a) 右键股票代码
Click $config.RightClickPos[0] $config.RightClickPos[1] "Right" 600

# (b) 悬停"显示列表"（等待子菜单展开）
Move-Mouse $config.MenuShowList[0] $config.MenuShowList[1] 600

# (c) 向右移动到子菜单"数据导出"（悬停展开下一级）
Move-Mouse $config.MenuDataExport[0] $config.MenuDataExport[1] 600

# (d) 向右移动到"导出所有数据" -> 点击
Click $config.MenuExportAll[0] $config.MenuExportAll[1] "Left" 2000

# Step 5: 导出弹窗 -> 设置路径 -> 2次下一步 -> 完成
Log "Step 5/6: 导出弹窗操作..."
Sleep-ms 2000

# (a) 点击路径输入框，设置保存路径
Log "  设置导出路径: $exportFile"
Click $config.FilePathInput[0] $config.FilePathInput[1] "Left" 500
Sleep-ms 300
Send-Keys "^a"
Sleep-ms 200
Send-Keys "$exportFile"
Sleep-ms 500

# (b) 第一次点击"下一步"
Log "  第1次点击 下一步..."
Click $config.NextButton[0] $config.NextButton[1] "Left" 1500

# (c) 第二次点击"下一步"
Log "  第2次点击 下一步..."
Click $config.NextButton[0] $config.NextButton[1] "Left" 1500

# (d) 点击"完成"
Log "  点击 完成..."
Click $config.FinishButton[0] $config.FinishButton[1] "Left" 3000

# 检查导出结果
if (Test-Path $exportFile) {
    Log "导出成功: $exportFile" "Green"
} else {
    $found = Get-ChildItem "$env:USERPROFILE\Desktop\*.xls" |
             Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($found) {
        Copy-Item $found.FullName $exportFile
        Log "从桌面复制: $($found.Name)" "Green"
    } else {
        Log "未找到导出文件，请手动放入: $exportDir" "Yellow"
        Read-Host "放入后按 Enter 继续"
    }
}

# Step 6: 触发后续流程
Log "Step 6/6: 运行 after_market.py..."
python3 "$PSScriptRoot\..\scripts\after_market.py"

Log "===== 全部完成 =====" "Green"
Log "摘要: data\summary\after_market_summary_${today}.txt"
