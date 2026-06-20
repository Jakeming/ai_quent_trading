"""
数据库连接诊断工具
快速检测当前数据库配置和连接状态
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()


def check_env_config():
    """检查环境变量配置"""
    print("="*60)
    print("1. 环境变量配置")
    print("="*60)
    
    db_url = os.getenv('DATABASE_URL')
    
    if not db_url:
        print("[ERROR] DATABASE_URL 未配置！")
        return False
    
    print(f"DATABASE_URL: {db_url}")
    
    if db_url.startswith('sqlite'):
        print("[OK] 使用 SQLite 数据库")
        
        # 提取文件路径
        db_path = db_url.replace('sqlite:///', '')
        print(f"数据库文件: {db_path}")
        
        if os.path.exists(db_path):
            print(f"[OK] 数据库文件存在 ({os.path.getsize(db_path)} bytes)")
        else:
            print("[WARNING] 数据库文件不存在，需要运行初始化")
            
    elif db_url.startswith('mysql'):
        print("[OK] 使用 MySQL 数据库")
        
        # 解析连接信息
        try:
            from urllib.parse import urlparse
            parsed = urlparse(db_url)
            print(f"主机: {parsed.hostname}")
            print(f"端口: {parsed.port}")
            print(f"数据库: {parsed.path.lstrip('/')}")
            print(f"用户: {parsed.username}")
        except Exception as e:
            print(f"[ERROR] 解析MySQL连接字符串失败: {e}")
    else:
        print(f"[ERROR] 未知的数据库类型: {db_url.split(':')[0]}")
        return False
    
    return True


def check_dependencies():
    """检查依赖包"""
    print("\n" + "="*60)
    print("2. Python依赖包")
    print("="*60)
    
    dependencies = {
        'sqlalchemy': 'SQLAlchemy ORM',
        'pymysql': 'MySQL驱动',
        'loguru': '日志系统',
        'python-dotenv': '环境变量'
    }
    
    all_installed = True
    
    for package, description in dependencies.items():
        try:
            __import__(package.replace('-', '_'))
            print(f"[OK] {package:20s} - {description}")
        except ImportError:
            print(f"[MISSING] {package:20s} - {description}")
            all_installed = False
    
    if not all_installed:
        print("\n[建议] 运行: pip install -r requirements.txt")
    
    return all_installed


def test_connection():
    """测试数据库连接"""
    print("\n" + "="*60)
    print("3. 数据库连接测试")
    print("="*60)
    
    db_url = os.getenv('DATABASE_URL')
    
    try:
        from sqlalchemy import create_engine, text
        engine = create_engine(db_url, echo=False)
        
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            value = result.fetchone()[0]
            
            if value == 1:
                print("[OK] 数据库连接成功！")
                
                # 获取数据库版本
                if db_url.startswith('sqlite'):
                    version = "SQLite (内置)"
                elif db_url.startswith('mysql'):
                    result = conn.execute(text("SELECT VERSION()"))
                    version = result.fetchone()[0]
                
                print(f"[INFO] 数据库版本: {version}")
                return True
            else:
                print("[ERROR] 连接测试失败")
                return False
                
    except Exception as e:
        print(f"[ERROR] 连接失败: {e}")
        
        # 提供解决方案
        if 'Connection refused' in str(e):
            print("\n[解决方案]")
            if db_url.startswith('mysql'):
                print("1. MySQL服务未启动")
                print("2. 以管理员身份运行PowerShell:")
                print("   Start-Service -Name MySQL")
                print("3. 或切换到SQLite（见 docs/MYSQL_SETUP.md）")
        elif 'No module named' in str(e):
            print("\n[解决方案]")
            print("缺少依赖包，运行: pip install -r requirements.txt")
        
        return False


def check_tables():
    """检查表结构"""
    print("\n" + "="*60)
    print("4. 数据表检查")
    print("="*60)
    
    db_url = os.getenv('DATABASE_URL')
    
    try:
        from sqlalchemy import create_engine, inspect
        
        engine = create_engine(db_url, echo=False)
        inspector = inspect(engine)
        
        tables = inspector.get_table_names()
        
        expected_tables = [
            'stock_limit_up',
            'ai_analysis_result', 
            'trade_record',
            'risk_event_log',
            'backtest_performance'
        ]
        
        print(f"找到的表: {len(tables)} 个")
        
        for table in expected_tables:
            if table in tables:
                print(f"[OK] {table}")
            else:
                print(f"[MISSING] {table}")
        
        missing = set(expected_tables) - set(tables)
        
        if missing:
            print(f"\n[WARNING] 缺少 {len(missing)} 个表")
            print("运行 python scripts/init_database.py 创建表")
            return False
        else:
            print("\n[OK] 所有必需的表都存在")
            return True
            
    except Exception as e:
        print(f"[ERROR] 检查失败: {e}")
        return False


def check_mysql_service():
    """检查MySQL服务状态（仅当使用MySQL时）"""
    db_url = os.getenv('DATABASE_URL')
    
    if not db_url.startswith('mysql'):
        return None  # 不适用
    
    print("\n" + "="*60)
    print("5. MySQL服务状态")
    print("="*60)
    
    try:
        import subprocess
        result = subprocess.run(
            ['powershell', '-Command', 'Get-Service -Name MySQL* | Select-Object Name, Status'],
            capture_output=True,
            text=True,
            encoding='utf-8'
        )
        
        print(result.stdout)
        
        if 'Running' in result.stdout:
            print("[OK] MySQL服务正在运行")
            return True
        else:
            print("[ERROR] MySQL服务未运行")
            print("\n[解决方案]")
            print("以管理员身份运行:")
            print("  Start-Service -Name MySQL")
            return False
            
    except Exception as e:
        print(f"[ERROR] 无法检查MySQL服务: {e}")
        return False


def main():
    """运行诊断"""
    print("\n" + "="*60)
    print("AI量化交易系统 - 数据库诊断工具")
    print("="*60 + "\n")
    
    results = []
    
    # 1. 检查配置
    results.append(("环境配置", check_env_config()))
    
    # 2. 检查依赖
    results.append(("依赖包", check_dependencies()))
    
    # 3. 测试连接
    results.append(("数据库连接", test_connection()))
    
    # 4. 检查表
    results.append(("数据表", check_tables()))
    
    # 5. 检查MySQL服务（如果使用MySQL）
    mysql_status = check_mysql_service()
    if mysql_status is not None:
        results.append(("MySQL服务", mysql_status))
    
    # 总结
    print("\n" + "="*60)
    print("诊断总结")
    print("="*60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "[OK]" if result else "[FAILED]"
        print(f"{status} {name}")
    
    print(f"\n总计: {passed}/{total} 通过")
    
    if passed == total:
        print("\n[SUCCESS] 数据库配置完全正常！")
        return 0
    else:
        print(f"\n[WARNING] {total - passed} 项检查失败")
        print("\n查看详细解决方案: docs/MYSQL_SETUP.md")
        return 1


if __name__ == '__main__':
    exit(main())
