"""
多数据源获取系统测试
"""
import sys
sys.path.insert(0, 'E:/ProgramData/ai_quant_trading')

from data.fetcher import fetch_limit_up, get_data_source_stats
from loguru import logger


def test_basic_fetch():
    """测试基本数据获取"""
    print("="*60)
    print("测试1: 基本数据获取（带缓存和故障转移）")
    print("="*60)
    
    try:
        data = fetch_limit_up(use_cache=True, fallback=True)
        
        if data:
            print(f"[OK] 成功获取 {len(data)} 条涨停记录\n")
            
            # 显示前3条
            print("前3条数据示例:")
            for i, record in enumerate(data[:3], 1):
                print(f"{i}. {record['stock_code']} {record['stock_name']}")
                print(f"   连续涨停: {record['continuous_limit_up']}次")
                print(f"   换手率: {record['turnover_rate']}%")
                print()
            
            return True
        else:
            print("[!] 未获取到数据（可能不是交易日）")
            return True
            
    except Exception as e:
        print(f"[X] 获取失败: {e}")
        return False


def test_data_source_stats():
    """测试数据源统计"""
    print("\n" + "="*60)
    print("测试2: 数据源状态统计")
    print("="*60)
    
    stats = get_data_source_stats()
    
    for name, info in stats.items():
        print(f"\n{name}:")
        print(f"  类型: {info['type']}")
        print(f"  优先级: {info['priority']}")
        print(f"  状态: {info['status']}")
        print(f"  总请求: {info['total_requests']}")
        print(f"  成功请求: {info['successful_requests']}")
        print(f"  成功率: {info['success_rate']}")
        print(f"  连续失败: {info['consecutive_failures']}")
        print(f"  最后请求: {info['last_request']}")
    
    return True


def test_no_cache():
    """测试不使用缓存"""
    print("\n" + "="*60)
    print("测试3: 强制从网络获取（不使用缓存）")
    print("="*60)
    
    try:
        data = fetch_limit_up(use_cache=False, fallback=True)
        
        if data:
            print(f"[OK] 成功获取 {len(data)} 条数据（来自网络）")
            return True
        else:
            print("[!] 未获取到数据")
            return True
            
    except Exception as e:
        print(f"[X] 获取失败: {e}")
        return False


def test_single_source():
    """测试单一数据源"""
    print("\n" + "="*60)
    print("测试4: 仅使用东方财富（禁用故障转移）")
    print("="*60)
    
    try:
        from data.adapters.base_adapter import fetch_limit_up_list
        
        data = fetch_limit_up_list()
        
        if data:
            print(f"[OK] 东方财富成功获取 {len(data)} 条数据")
            return True
        else:
            print("[!] 东方财富未返回数据")
            return True
            
    except Exception as e:
        print(f"[X] 东方财富失败: {e}")
        print("  建议: 启用故障转移以使用备用数据源")
        return False


def main():
    """运行所有测试"""
    print("\n" + "="*60)
    print("多数据源获取系统 - 完整测试")
    print("="*60 + "\n")
    
    results = []
    
    # 测试1: 基本获取
    results.append(("基本获取", test_basic_fetch()))
    
    # 测试2: 数据统计
    results.append(("数据统计", test_data_source_stats()))
    
    # 测试3: 无缓存
    results.append(("无缓存获取", test_no_cache()))
    
    # 测试4: 单一数据源
    results.append(("单一数据源", test_single_source()))
    
    # 总结
    print("\n" + "="*60)
    print("测试总结")
    print("="*60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "[OK] 通过" if result else "[X] 失败"
        print(f"{name}: {status}")
    
    print(f"\n总计: {passed}/{total} 通过")
    
    if passed == total:
        print("\n[SUCCESS] 所有测试通过！")
        return 0
    else:
        print(f"\n[WARNING] {total - passed} 个测试失败")
        return 1


if __name__ == '__main__':
    exit(main())
