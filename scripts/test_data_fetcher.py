"""
数据获取测试脚本
测试涨停数据抓取功能
"""
import sys
import os

# 自动获取项目根目录
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from data.adapters.base_adapter import fetch_limit_up_list
from datetime import datetime

def test_fetch_limit_up():
    """测试获取涨停列表"""
    print("=" * 60)
    print("测试: 获取涨停股票列表")
    print("=" * 60)
    
    try:
        # 获取今日涨停数据
        print("\n正在从东方财富获取数据...")
        data = fetch_limit_up_list()
        
        if not data:
            print("⚠ 未获取到数据（可能不是交易日或API限制）")
            return False
        
        print(f"\n✓ 成功获取 {len(data)} 条涨停记录\n")
        
        # 显示前5条数据
        print("前5条数据示例:")
        print("-" * 60)
        for i, record in enumerate(data[:5], 1):
            print(f"{i}. {record['stock_code']} {record['stock_name']}")
            print(f"   连续涨停: {record['continuous_limit_up']}次")
            print(f"   换手率: {record['turnover_rate']}%")
            print(f"   首次封板: {record['first_limit_up_time']}")
            reason = record.get('reason', '')
            if reason and isinstance(reason, str):
                print(f"   涨停原因: {reason[:50]}...")
            else:
                print(f"   涨停原因: 无")
            print()
        
        # 数据质量检查
        print("数据质量检查:")
        issues = []
        
        for record in data:
            if not record['stock_code'] or len(record['stock_code']) != 6:
                issues.append(f"股票代码格式错误: {record['stock_code']}")
            if not record['stock_name']:
                issues.append(f"股票名称为空: {record['stock_code']}")
            if record['turnover_rate'] < 0:
                issues.append(f"换手率为负: {record['stock_code']}")
        
        if issues:
            print(f"  ⚠ 发现 {len(issues)} 个问题:")
            for issue in issues[:5]:
                print(f"    - {issue}")
        else:
            print("  ✓ 数据质量检查通过")
        
        # 统计信息
        continuous_counts = {}
        for record in data:
            count = record['continuous_limit_up']
            continuous_counts[count] = continuous_counts.get(count, 0) + 1
        
        print(f"\n连续涨停分布:")
        for count in sorted(continuous_counts.keys()):
            print(f"  {count}连板: {continuous_counts[count]}只")
        
        return True
        
    except Exception as e:
        print(f"\n✗ 获取数据失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_save_to_database():
    """测试保存到数据库"""
    print("\n" + "=" * 60)
    print("测试: 保存数据到数据库")
    print("=" * 60)
    
    try:
        from data.storage import storage
        
        # 获取少量数据用于测试
        print("\n正在获取测试数据...")
        data = fetch_limit_up_list()
        
        if not data:
            print("⚠ 无数据可保存")
            return False
        
        # 只保存前3条作为测试
        test_data = data[:3]
        
        print(f"准备保存 {len(test_data)} 条记录...")
        count = storage.save_limit_up_list(test_data)
        
        print(f"✓ 成功保存 {count} 条记录")
        
        # 验证保存
        session = storage.get_session()
        from data_storage.init_db import StockLimitUp
        
        today = datetime.now().date()
        result = session.query(StockLimitUp).filter_by(limit_up_date=today).all()
        session.close()
        
        print(f"✓ 数据库中有 {len(result)} 条今日记录")
        
        return True
        
    except Exception as e:
        print(f"✗ 保存失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    import sys
    
    print("="*60)
    print("数据获取测试 - 带重试机制")
    print("="*60)
    
    success = True
    
    # 添加整体重试逻辑
    max_retries = 2
    for attempt in range(1, max_retries + 1):
        print(f"\n>>> 第 {attempt} 轮测试")
        print("-" * 60)
        
        try:
            if not test_fetch_limit_up():
                if attempt < max_retries:
                    print(f"\n⚠ 第一次尝试失败，等待5秒后重试...")
                    import time
                    time.sleep(5)
                    continue
                else:
                    success = False
            else:
                # 只有获取成功才尝试保存
                if not test_save_to_database():
                    success = False
                break
        except Exception as e:
            print(f"\n✗ 测试异常: {e}")
            if attempt < max_retries:
                print(f"等待5秒后重试...")
                import time
                time.sleep(5)
                continue
            else:
                success = False
    
    print("\n" + "="*60)
    if success:
        print("✓ 数据获取测试全部通过！")
        print("="*60)
        sys.exit(0)
    else:
        print("✗ 部分测试失败")
        print("\n可能原因:")
        print("1. 网络连接不稳定")
        print("2. 东方财富API限流")
        print("3. 非交易时间（无涨停数据）")
        print("4. API接口临时不可用")
        print("\n建议:")
        print("- 检查网络连接")
        print("- 稍后再试")
        print("- 查看日志文件了解详情")
        print("="*60)
        sys.exit(1)
