"""
数据库连接测试脚本
用于快速验证数据库是否正常工作
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

def test_connection():
    """测试基本连接"""
    db_url = os.getenv('DATABASE_URL')
    print("测试1: 数据库连接...")
    
    try:
        engine = create_engine(db_url, echo=False, pool_pre_ping=True)
        
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            assert result.fetchone()[0] == 1
            
        print("  ✓ 连接成功")
        return True
    except Exception as e:
        print(f"  ✗ 连接失败: {e}")
        return False

def test_insert_select():
    """测试插入和查询"""
    from data.storage import storage
    
    print("\n测试2: 数据插入和查询...")
    
    try:
        # 插入一条测试数据
        test_record = {
            'stock_code': '000001',
            'stock_name': '测试股票',
            'limit_up_date': datetime.now().date(),
            'continuous_limit_up': 1,
            'first_limit_up_time': datetime.strptime('09:30:00', '%H:%M:%S').time(),
            'last_limit_up_time': datetime.strptime('09:30:00', '%H:%M:%S').time(),
            'limit_up_open_times': 0,
            'turnover_rate': 5.5,
            'volume_ratio': 2.0,
            'market_cap': 100.5,
            'reason': '测试原因',
            'is_st': 0,
            'created_at': datetime.now()
        }
        
        count = storage.save_limit_up_list([test_record])
        print(f"  ✓ 插入 {count} 条记录")
        
        # 查询刚才插入的数据
        session = storage.get_session()
        from data_storage.init_db import StockLimitUp
        result = session.query(StockLimitUp).filter_by(stock_code='000001').first()
        session.close()
        
        if result:
            print(f"  ✓ 查询成功: {result.stock_name}")
            return True
        else:
            print("  ✗ 查询失败: 未找到记录")
            return False
            
    except Exception as e:
        print(f"  ✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def cleanup_test_data():
    """清理测试数据"""
    print("\n清理测试数据...")
    
    try:
        from data.storage import storage
        from data_storage.init_db import StockLimitUp
        
        session = storage.get_session()
        session.query(StockLimitUp).filter_by(stock_code='000001').delete()
        session.commit()
        session.close()
        
        print("  ✓ 测试数据已清理")
    except Exception as e:
        print(f"  ✗ 清理失败: {e}")

if __name__ == '__main__':
    print("=" * 60)
    print("数据库连接测试")
    print("=" * 60)
    
    success = True
    
    if not test_connection():
        success = False
    
    if success and not test_insert_select():
        success = False
    
    if success:
        cleanup_test_data()
    
    print("\n" + "=" * 60)
    if success:
        print("✓ 所有测试通过！数据库工作正常")
    else:
        print("✗ 部分测试失败，请检查配置")
    print("=" * 60)
