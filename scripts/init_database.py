"""
数据库初始化执行脚本（支持MySQL和SQLite）
检查数据库连接并创建所有表
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

def check_database_connection():
    """检查数据库连接是否正常"""
    db_url = os.getenv('DATABASE_URL')
    print(f"尝试连接数据库: {db_url}")
    
    try:
        engine = create_engine(db_url, echo=False)
        
        with engine.connect() as conn:
            # 测试基本查询
            result = conn.execute(text("SELECT 1"))
            assert result.fetchone()[0] == 1
            
        print(f"✓ 数据库连接成功")
        return True
    except Exception as e:
        print(f"✗ 数据库连接失败: {e}")
        print("\n请检查:")
        print("1. 数据库服务是否已启动")
        print("2. 用户名密码是否正确")
        print("3. .env中的DATABASE_URL配置是否正确")
        print("\n提示: 如果没有MySQL，可以使用SQLite进行测试")
        print("      将 .env 中的 DATABASE_URL 改为:")
        print("      DATABASE_URL=sqlite:///ai_quant_trading.db")
        return False

def init_tables():
    """使用SQLAlchemy模型创建所有表"""
    from data_storage.init_db import Base
    
    db_url = os.getenv('DATABASE_URL')
    
    try:
        engine = create_engine(db_url, echo=True)  # echo=True显示SQL语句
        
        # 创建所有表
        Base.metadata.create_all(engine)
        print("✓ 所有数据表创建成功")
        
        # 验证表是否创建
        with engine.connect() as conn:
            if 'mysql' in db_url:
                result = conn.execute(text("SHOW TABLES"))
                tables = [row[0] for row in result.fetchall()]
            else:  # SQLite
                result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
                tables = [row[0] for row in result.fetchall() if not row[0].startswith('sqlite_')]
            
            print(f"\n已创建的表:")
            for table in tables:
                print(f"  - {table}")
                
        return True
    except Exception as e:
        print(f"✗ 创建表失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def verify_tables():
    """验证所有必需的表是否存在"""
    from sqlalchemy import inspect
    
    db_url = os.getenv('DATABASE_URL')
    engine = create_engine(db_url, echo=False)
    
    required_tables = [
        'stock_limit_up',
        'ai_analysis_result', 
        'trade_record',
        'risk_event_log',
        'backtest_performance'
    ]
    
    inspector = inspect(engine)
    existing_tables = inspector.get_table_names()
    
    print("\n表结构验证:")
    all_exist = True
    for table in required_tables:
        if table in existing_tables:
            print(f"  ✓ {table}")
        else:
            print(f"  ✗ {table} - 缺失")
            all_exist = False
            
    return all_exist

if __name__ == '__main__':
    print("=" * 60)
    print("AI量化交易系统 - 数据库初始化")
    print("=" * 60)
    
    # 1. 检查数据库连接
    if not check_database_connection():
        print("\n" + "=" * 60)
        print("建议: 使用SQLite进行快速测试")
        print("1. 修改 .env 文件:")
        print("   DATABASE_URL=sqlite:///ai_quant_trading.db")
        print("2. 重新运行此脚本")
        print("=" * 60)
        sys.exit(1)
    
    # 2. 创建表
    if not init_tables():
        sys.exit(1)
    
    # 3. 验证表结构
    if not verify_tables():
        print("\n⚠ 警告: 部分表未创建成功")
        sys.exit(1)
    
    print("\n" + "=" * 60)
    print("✓ 数据库初始化完成！")
    print("=" * 60)
