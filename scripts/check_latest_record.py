"""
查看最新的涨停记录
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from data_storage.init_db import StockLimitUp


def main():
    db_path = os.path.join(os.path.dirname(__file__), '..', 'data_storage', 'ai_quant_trading.db')
    db_url = f"sqlite:///{db_path}"
    
    engine = create_engine(db_url, echo=False)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # 查询最新的5条记录
        results = session.query(StockLimitUp).order_by(
            StockLimitUp.created_at.desc()
        ).limit(5).all()
        
        print("\n" + "="*100)
        print("最新的5条涨停记录:")
        print("="*100)
        
        for i, stock in enumerate(results, 1):
            print(f"\n记录 {i}:")
            print(f"  代码: {stock.stock_code}")
            print(f"  名称: {stock.stock_name}")
            print(f"  涨跌幅: {float(stock.change_pct) if stock.change_pct else 'N/A'}%")
            print(f"  现价: {float(stock.current_price) if stock.current_price else 'N/A'}")
            print(f"  换手率: {float(stock.turnover_rate) if stock.turnover_rate else 0}%")
            print(f"  量比: {float(stock.volume_ratio) if stock.volume_ratio else 0}")
            print(f"  连板: {stock.continuous_limit_up}天")
            print(f"  流通市值: {float(stock.circulating_market_value) / 100000000 if stock.circulating_market_value else 0:.2f}亿")
            print(f"  创建时间: {stock.created_at}")
        
        print("\n" + "="*100)
        
    finally:
        session.close()


if __name__ == '__main__':
    main()
