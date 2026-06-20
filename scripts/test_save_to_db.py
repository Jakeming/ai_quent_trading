"""
测试将今日涨停数据存储到SQLite数据库
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, date
from decimal import Decimal
from data.adapters.stable_sources import fetch_limit_up_stable
from data_storage.init_db import StockLimitUp
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from loguru import logger


def save_to_sqlite(limit_up_data: list) -> int:
    """
    将涨停数据保存到SQLite数据库
    
    :param limit_up_data: 涨停股票列表
    :return: 保存的记录数
    """
    # 使用SQLite数据库（开发环境推荐）
    db_path = os.path.join(os.path.dirname(__file__), '..', 'data_storage', 'ai_quant_trading.db')
    db_url = f"sqlite:///{db_path}"
    
    logger.info(f"连接数据库: {db_url}")
    engine = create_engine(db_url, echo=False)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    saved_count = 0
    try:
        for stock in limit_up_data:
            # 转换数据类型以匹配数据库模型
            record = StockLimitUp(
                stock_code=stock.get('stock_code', ''),
                stock_name=stock.get('stock_name', ''),
                limit_up_date=date.today(),
                continuous_limit_up=stock.get('continuous_limit_up', 1),
                first_limit_up_time=None,  # 需要从字符串转换为Time类型
                last_limit_up_time=None,
                limit_up_open_times=stock.get('limit_open_count', 0),
                turnover_rate=Decimal(str(stock.get('turnover_rate', 0))),
                volume_ratio=Decimal(str(stock.get('volume_ratio', 0))),
                market_cap=Decimal(str(stock.get('circulating_market_value', 0))),
                reason=stock.get('reason', ''),
                is_st=1 if 'ST' in stock.get('stock_name', '') else 0,
                created_at=datetime.now()
            )
            
            # 使用merge实现存在则更新，不存在则插入
            session.merge(record)
            saved_count += 1
        
        session.commit()
        logger.success(f"成功保存 {saved_count} 条涨停记录到数据库")
        
    except Exception as e:
        session.rollback()
        logger.error(f"保存失败: {e}")
        raise
    finally:
        session.close()
    
    return saved_count


def query_today_limit_up():
    """查询今日涨停数据"""
    db_path = os.path.join(os.path.dirname(__file__), '..', 'data_storage', 'ai_quant_trading.db')
    db_url = f"sqlite:///{db_path}"
    
    engine = create_engine(db_url, echo=False)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # 查询今日涨停
        today = date.today()
        results = session.query(StockLimitUp).filter(
            StockLimitUp.limit_up_date == today
        ).all()
        
        logger.info(f"查询到 {len(results)} 条今日涨停记录")
        
        if results:
            print("\n" + "="*80)
            print(f"数据库中今日({today})的涨停股票:")
            print("="*80)
            print(f"{'序号':<6} {'代码':<10} {'名称':<12} {'连板':<8} {'换手率':<10} {'量比':<10}")
            print("-" * 80)
            
            for i, stock in enumerate(results, 1):
                print(f"{i:<6} {stock.stock_code:<10} {stock.stock_name:<12} "
                      f"{stock.continuous_limit_up:>4}天   {float(stock.turnover_rate):>8.2f}% "
                      f"{float(stock.volume_ratio):>8.2f}")
            
            print("="*80)
        
        return results
        
    except Exception as e:
        logger.error(f"查询失败: {e}")
        raise
    finally:
        session.close()


def main():
    """主函数"""
    print("\n" + "="*80)
    print("测试: 将今日涨停数据存储到SQLite数据库")
    print("="*80)
    
    try:
        # 步骤1: 获取今日涨停数据
        print("\n[1/3] 获取今日涨停数据...")
        limit_up_data = fetch_limit_up_stable(source='auto')
        
        if not limit_up_data:
            print("[!] 今日无涨停数据（可能非交易日或数据源暂时不可用）")
            return
        
        print(f"[OK] 成功获取 {len(limit_up_data)} 只涨停股票")
        
        # 显示获取的数据
        print("\n获取到的涨停股票:")
        for i, stock in enumerate(limit_up_data[:5], 1):  # 只显示前5个
            print(f"  {i}. {stock['stock_code']} {stock['stock_name']} "
                  f"(涨跌幅: {stock.get('change_pct', 0):.2f}%)")
        if len(limit_up_data) > 5:
            print(f"  ... 还有 {len(limit_up_data) - 5} 只")
        
        # 步骤2: 保存到数据库
        print("\n[2/3] 保存到SQLite数据库...")
        saved_count = save_to_sqlite(limit_up_data)
        print(f"[OK] 成功保存 {saved_count} 条记录")
        
        # 步骤3: 验证数据
        print("\n[3/3] 验证数据库中的数据...")
        query_today_limit_up()
        
        print("\n" + "="*80)
        print("[SUCCESS] 测试完成！")
        print("="*80)
        print("\n数据库文件位置:")
        db_path = os.path.join(os.path.dirname(__file__), '..', 'data_storage', 'ai_quant_trading.db')
        print(f"  {os.path.abspath(db_path)}")
        print("\n可以使用SQLite工具查看数据，例如:")
        print("  - DB Browser for SQLite")
        print("  - DBeaver")
        print("  - DataGrip")
        
    except Exception as e:
        print(f"\n[X] 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
