"""
快速测试：使用腾讯财经API获取涨停数据并保存到SQLite
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, date
from decimal import Decimal
from data.adapters.stable_sources import fetch_limit_up_from_tencent
from data_storage.init_db import StockLimitUp
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from loguru import logger


def main():
    """主函数"""
    print("\n" + "="*80)
    print("快速测试: 将今日涨停数据存储到SQLite数据库")
    print("="*80)
    
    try:
        # 步骤1: 获取今日涨停数据（使用腾讯财经，速度快）
        print("\n[1/3] 获取今日涨停数据（腾讯财经API）...")
        limit_up_data = fetch_limit_up_from_tencent()
        
        if not limit_up_data:
            print("[!] 今日无涨停数据")
            return
        
        print(f"[OK] 成功获取 {len(limit_up_data)} 只涨停股票")
        
        # 显示前5个
        print("\n获取到的涨停股票（前5个）:")
        for i, stock in enumerate(limit_up_data[:5], 1):
            print(f"  {i}. {stock['stock_code']} {stock['stock_name']} "
                  f"(涨跌幅: {stock.get('change_pct', 0):.2f}%)")
        
        # 步骤2: 保存到SQLite数据库
        print("\n[2/3] 保存到SQLite数据库...")
        
        db_path = os.path.join(os.path.dirname(__file__), '..', 'data_storage', 'ai_quant_trading.db')
        db_url = f"sqlite:///{db_path}"
        
        logger.info(f"连接数据库: {db_url}")
        engine = create_engine(db_url, echo=False)
        Session = sessionmaker(bind=engine)
        session = Session()
        
        saved_count = 0
        try:
            for stock in limit_up_data:
                record = StockLimitUp(
                    stock_code=stock.get('stock_code', ''),
                    stock_name=stock.get('stock_name', ''),
                    limit_up_date=date.today(),
                    change_pct=Decimal(str(stock.get('change_pct', 0))),
                    current_price=Decimal(str(stock.get('current_price', 0))),
                    continuous_limit_up=stock.get('continuous_limit_up', 1),
                    first_limit_up_time=None,
                    last_limit_up_time=None,
                    limit_up_open_times=stock.get('limit_open_count', 0),
                    turnover_rate=Decimal(str(stock.get('turnover_rate', 0))),
                    volume_ratio=Decimal(str(stock.get('volume_ratio', 0))),
                    market_cap=Decimal(str(stock.get('circulating_market_value', 0))),
                    circulating_market_value=Decimal(str(stock.get('circulating_market_value', 0))),
                    reason=stock.get('reason', ''),
                    industry=stock.get('industry', ''),
                    is_st=1 if 'ST' in stock.get('stock_name', '') else 0,
                    created_at=datetime.now()
                )
                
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
        
        print(f"[OK] 成功保存 {saved_count} 条记录")
        
        # 步骤3: 验证数据
        print("\n[3/3] 验证数据库中的数据...")
        
        session = Session()
        try:
            today = date.today()
            results = session.query(StockLimitUp).filter(
                StockLimitUp.limit_up_date == today
            ).all()
            
            print(f"[OK] 数据库中查询到 {len(results)} 条今日涨停记录")
            
            if results:
                print("\n" + "="*100)
                print(f"数据库中今日({today})的涨停股票:")
                print("="*100)
                print(f"{'序号':<6} {'代码':<10} {'名称':<12} {'涨跌幅':<10} {'现价':<10} {'换手率':<10} {'量比':<10} {'连板':<8} {'流通市值(亿)':<12}")
                print("-" * 100)
                
                for i, stock in enumerate(results[:10], 1):  # 只显示前10个
                    # 涨跌幅
                    change_pct = f"{float(stock.change_pct):.2f}%" if stock.change_pct else "N/A"
                    
                    # 当前价格
                    current_price = f"{float(stock.current_price):.2f}" if stock.current_price else "N/A"
                    
                    # 换手率
                    turnover = f"{float(stock.turnover_rate):.2f}%" if stock.turnover_rate else "0.00%"
                    
                    # 量比
                    volume_ratio = f"{float(stock.volume_ratio):.2f}" if stock.volume_ratio else "0.00"
                    
                    # 连板天数
                    continuous = f"{stock.continuous_limit_up}天" if stock.continuous_limit_up else "1天"
                    
                    # 流通市值（转换为亿元）
                    market_value = float(stock.circulating_market_value) / 100000000 if stock.circulating_market_value else 0
                    market_value_str = f"{market_value:.2f}"
                    
                    print(f"{i:<6} {stock.stock_code:<10} {stock.stock_name:<12} "
                          f"{change_pct:<10} {current_price:<10} {turnover:<10} {volume_ratio:<10} {continuous:<8} {market_value_str:<12}")
                
                if len(results) > 10:
                    print(f"... 还有 {len(results) - 10} 条记录")
                
                print("="*100)
            
        finally:
            session.close()
        
        print("\n" + "="*80)
        print("[SUCCESS] 测试完成！")
        print("="*80)
        print(f"\n数据库文件位置:")
        print(f"  {os.path.abspath(db_path)}")
        print(f"\n文件大小: {os.path.getsize(db_path) / 1024:.2f} KB")
        
    except Exception as e:
        print(f"\n[X] 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
