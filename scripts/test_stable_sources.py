"""
稳定数据源测试脚本
测试各个数据源的可用性（修复版）
"""
import sys
import os

# 将项目根目录添加到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.adapters.stable_sources import (
    fetch_limit_up_from_mootdx,
    fetch_limit_up_from_tencent,
    fetch_limit_up_stable
)


def divider(title):
    """打印带标题的分隔线"""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def show_sample(data, count=3):
    """显示前 count 条数据"""
    if not data:
        print("  (空数据)")
        return

    for i, stock in enumerate(data[:count], 1):
        print(f"  {i}. {stock.get('stock_code', '?')} {stock.get('stock_name', '?')}")
        print(f"     涨跌幅: {stock.get('change_pct', '?')}%")
        print(f"     现价: {stock.get('current_price', '?')}")
        turnover = stock.get('turnover_rate', '?')
        print(f"     换手率: {turnover}%" if turnover != '?' else f"     换手率: ?")
        reason = stock.get('reason', '')
        if reason:
            print(f"     涨停原因: {str(reason)[:50]}")
        print()


def test_mootdx():
    """测试mootdx（通达信TCP）"""
    divider("测试: mootdx (通达信TCP协议)")

    try:
        import mootdx
        print("  [OK] mootdx 已安装")
    except ImportError:
        print("  [X] mootdx 未安装")
        print("  安装命令: pip install mootdx")
        return False

    try:
        data = fetch_limit_up_from_mootdx()
        if data:
            print(f"  [OK] 成功获取 {len(data)} 条涨停记录\n")
            show_sample(data)
            return True
        else:
            print("  [!] 返回空数据（可能非交易日）")
            return True
    except Exception as e:
        print(f"  [X] 失败: {e}")
        return False


def test_tencent():
    """测试腾讯财经"""
    divider("测试: 腾讯财经API")

    try:
        data = fetch_limit_up_from_tencent()
        if data:
            print(f"  [OK] 成功获取 {len(data)} 条涨停记录\n")
            show_sample(data)
            return True
        else:
            print("  [!] 返回空数据（可能非交易日）")
            return True
    except Exception as e:
        print(f"  [X] 失败: {e}")
        return False


def test_auto():
    """测试自动选择数据源"""
    divider("测试: 自动选择数据源")

    try:
        data = fetch_limit_up_stable(source='auto')
        if data:
            print(f"  [OK] 成功获取 {len(data)} 条涨停记录\n")
            show_sample(data)
            return True
        else:
            print("  [!] 返回空数据")
            return True
    except Exception as e:
        print(f"  [X] 失败: {e}")
        return False


def main():
    """运行所有测试"""
    print("=" * 60)
    print("  数据源诊断测试")
    print(f"  时间: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    results = [
        ("mootdx (通达信TCP)", test_mootdx()),
        ("腾讯财经API", test_tencent()),
        ("自动选择", test_auto()),
    ]

    # 汇总
    print("\n")
    divider("测试汇总")

    passed = sum(1 for _, r in results if r)
    total = len(results)

    for name, result in results:
        status = "[OK] 通过" if result else "[X] 失败"
        print(f"  {status}  {name}")

    print(f"\n  总计: {passed}/{total} 通过")

    if passed == total:
        print("\n  [SUCCESS] 所有数据源测试通过！")
        print("  数据获取层已就绪，可以进入策略开发阶段。")
        return 0
    else:
        print(f"\n  [WARNING] {total - passed} 个测试失败")
        print("\n  建议排查:")
        print("  1. 检查网络连接是否正常")
        print("  2. pip install mootdx（如未安装）")
        print("  3. 非交易时间可能无数据，属正常现象")
        print("  4. 查看详细文档: docs/STABLE_DATA_SOURCES.md")
        return 1


if __name__ == '__main__':
    exit(main())
