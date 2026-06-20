"""
全网数据源健康检查脚本
一键测试所有数据源的连通性和数据质量
在 Windows 上运行: python scripts/health_check.py
"""
import sys
import os
import time
import json

# 项目根目录
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


def divider(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def log(msg, status="INFO"):
    icons = {"OK": "✓", "FAIL": "✗", "WARN": "⚠", "INFO": "●", "SKIP": "→"}
    icon = icons.get(status, "●")
    print(f"  {icon} {msg}")


class HealthCheck:
    """健康检查器"""

    def __init__(self):
        self.results = []
        self.start_time = time.time()

    def record(self, name, passed, detail=""):
        self.results.append({
            "name": name,
            "passed": passed,
            "detail": detail,
            "time": time.time() - self.start_time
        })
        status = "OK" if passed else "FAIL"
        log(f"{name}: {detail}", status)

    def summary(self):
        divider("健康检查汇总")

        passed = sum(1 for r in self.results if r["passed"])
        total = len(self.results)
        duration = time.time() - self.start_time

        print(f"\n  耗时: {duration:.1f} 秒")
        print(f"  结果: {passed}/{total} 通过\n")

        for r in self.results:
            icon = "✓" if r["passed"] else "✗"
            print(f"  {icon}  {r['name']}")

        print()
        if passed == total:
            log("所有检查通过！系统就绪 ✓", "OK")
        else:
            log(f"{total - passed} 项失败，请排查后重试", "FAIL")

        # 输出 JSON 供程序解析
        report_path = os.path.join(PROJECT_ROOT, "logs", "health_check_report.json")
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump({
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "passed": passed,
                "total": total,
                "duration": round(duration, 1),
                "results": self.results
            }, f, ensure_ascii=False, indent=2)
        log(f"报告已保存: {report_path}", "INFO")


def check_data_sources(hc):
    """检查数据源连通性"""
    divider("数据源检查")

    # ---- 1. 东方财富 ----
    try:
        from data.adapters.base_adapter import fetch_limit_up_list
        data = fetch_limit_up_list()
        count = len(data) if data else 0
        hc.record("东方财富 API", True, f"获取 {count} 条涨停记录")
        if data:
            log(f"  示例: {data[0]['stock_code']} {data[0]['stock_name']}", "INFO")
    except Exception as e:
        hc.record("东方财富 API", False, str(e)[:80])

    # ---- 2. mootdx ----
    try:
        import mootdx
        hc.record("mootdx 依赖", True, f"版本: {mootdx.__version__}")
    except ImportError:
        hc.record("mootdx 依赖", False, "未安装 (pip install mootdx)")
    except Exception as e:
        hc.record("mootdx 依赖", False, str(e)[:80])

    # ---- 3. 腾讯财经 ----
    try:
        from data.adapters.stable_sources import fetch_limit_up_from_tencent
        data = fetch_limit_up_from_tencent()
        count = len(data) if data else 0
        hc.record("腾讯财经 API", True, f"获取 {count} 条涨停记录")
    except Exception as e:
        hc.record("腾讯财经 API", False, str(e)[:80])

    # ---- 4. 自动选择 ----
    try:
        from data.adapters.stable_sources import fetch_limit_up_stable
        data = fetch_limit_up_stable(source='auto')
        count = len(data) if data else 0
        hc.record("自动选择数据源", True, f"获取 {count} 条记录")
    except Exception as e:
        hc.record("自动选择数据源", False, str(e)[:80])


def check_data_pipeline(hc):
    """检查数据管道（获取 → 缓存 → 存储）"""
    divider("数据管道检查")

    # ---- 5. 缓存层 ----
    try:
        from data.fetcher import DataCache, fetch_limit_up
        cache = DataCache()
        # 写入测试
        test_key = "_health_check_test_"
        cache.set(test_key, [{"test": True}])
        cached = cache.get(test_key)
        if cached and cached[0].get("test"):
            hc.record("数据缓存", True, "读写正常")
            # 清理测试数据
            import json
            from pathlib import Path
            cache_file = Path(PROJECT_ROOT) / "data" / "cache" / "limit_up_cache.json"
            if cache_file.exists():
                with open(cache_file, 'r', encoding='utf-8') as f:
                    c = json.load(f)
                c.pop(test_key, None)
                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump(c, f, ensure_ascii=False, indent=2)
        else:
            hc.record("数据缓存", False, "读写异常")
    except Exception as e:
        hc.record("数据缓存", False, str(e)[:80])

    # ---- 6. 数据库 ----
    try:
        from data_storage.init_db import StockLimitUp
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        import os
        from dotenv import load_dotenv

        load_dotenv()
        db_url = os.getenv('DATABASE_URL', '')
        if not db_url:
            hc.record("数据库连接", False, "未配置 DATABASE_URL")
        else:
            engine = create_engine(db_url, echo=False)
            conn = engine.connect()
            conn.close()
            hc.record("数据库连接", True, f"连接成功 ({db_url.split('://')[0]})")
    except Exception as e:
        hc.record("数据库连接", False, str(e)[:80])

    # ---- 7. 统一获取接口 ----
    try:
        from data.fetcher import fetch_limit_up
        data = fetch_limit_up(use_cache=True, fallback=True)
        count = len(data) if data else 0
        hc.record("统一获取接口", True, f"获取 {count} 条记录")
    except Exception as e:
        hc.record("统一获取接口", False, str(e)[:80])


def check_environment(hc):
    """检查运行环境"""
    divider("运行环境检查")

    checks = [
        ("Python 版本", sys.version.split()[0] >= "3.10", sys.version.split()[0]),
    ]

    # 检查关键依赖
    deps = [
        ("requests", "requests"),
        ("pandas", "pandas"),
        ("numpy", "numpy"),
        ("loguru", "loguru"),
        ("sqlalchemy", "sqlalchemy"),
        ("python-dotenv", "dotenv"),
    ]

    for name, import_name in deps:
        try:
            mod = __import__(import_name)
            ver = getattr(mod, "__version__", "?")
            checks.append((name, True, ver))
        except ImportError:
            checks.append((name, False, "未安装"))

    for name, passed, detail in checks:
        hc.record(f"依赖: {name}", passed, detail)


def check_config(hc):
    """检查配置文件"""
    divider("配置文件检查")

    env_path = os.path.join(PROJECT_ROOT, ".env")
    if os.path.exists(env_path):
        from dotenv import load_dotenv
        load_dotenv()

        # 检查关键配置
        keys = {
            "INITIAL_CAPITAL": "初始资金",
            "STOP_LOSS_RATIO": "止损比例",
            "MAX_SINGLE_STOCK_RATIO": "单股最大仓位",
            "MAX_DAILY_LOSS": "日最大亏损",
        }

        all_ok = True
        for key, label in keys.items():
            val = os.getenv(key)
            if val:
                hc.record(f"配置: {label}", True, f"{key}={val}")
            else:
                hc.record(f"配置: {label}", False, f"{key} 未设置")
                all_ok = False
    else:
        hc.record("配置文件", False, ".env 不存在")


def main():
    print("=" * 60)
    print("  AI 量化交易系统 · 全网健康检查")
    print(f"  时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  项目: {PROJECT_ROOT}")
    print("=" * 60)

    hc = HealthCheck()

    # 依次执行各模块检查
    check_environment(hc)
    check_config(hc)
    check_data_sources(hc)
    check_data_pipeline(hc)

    # 汇总
    hc.summary()

    # 最终结果
    passed = sum(1 for r in hc.results if r["passed"])
    total = len(hc.results)
    return 0 if passed == total else 1


if __name__ == '__main__':
    exit(main())
