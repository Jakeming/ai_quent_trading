# data_storage/init_db.py
"""
数据库初始化脚本（MySQL版）
运行：python data_storage/init_db.py
"""
from sqlalchemy import create_engine, Column, String, Integer, Float, Date, Time, Text, DateTime, DECIMAL
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

Base = declarative_base()

class StockLimitUp(Base):
    __tablename__ = 'stock_limit_up'
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10))
    stock_name = Column(String(50))
    limit_up_date = Column(Date)
    change_pct = Column(DECIMAL(10,2))  # 涨跌幅
    current_price = Column(DECIMAL(10,3))  # 当前价格
    continuous_limit_up = Column(Integer)
    first_limit_up_time = Column(Time)
    last_limit_up_time = Column(Time)
    limit_up_open_times = Column(Integer)
    turnover_rate = Column(DECIMAL(10,2))
    volume_ratio = Column(DECIMAL(10,2))
    market_cap = Column(DECIMAL(15,2))
    circulating_market_value = Column(DECIMAL(15,2))  # 流通市值
    reason = Column(Text)
    industry = Column(String(50))  # 所属行业
    is_st = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.now)

class AIAnalysisResult(Base):
    __tablename__ = 'ai_analysis_result'
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10))
    analysis_date = Column(Date)
    fundamental_summary = Column(Text)
    technical_score = Column(Integer)
    sentiment_score = Column(Integer)
    final_decision = Column(String(20))
    decision_reason = Column(Text)
    risk_level = Column(String(10))
    prompt_used = Column(Text)
    llm_response_raw = Column(Text)

class TradeRecord(Base):
    __tablename__ = 'trade_record'
    id = Column(Integer, primary_key=True, autoincrement=True)
    trade_id = Column(String(64), unique=True)
    stock_code = Column(String(10))
    trade_type = Column(String(10))
    trade_price = Column(DECIMAL(10,3))
    trade_volume = Column(Integer)
    trade_amount = Column(DECIMAL(15,2))
    commission_fee = Column(DECIMAL(10,2))
    stamp_tax = Column(DECIMAL(10,2))
    transfer_fee = Column(DECIMAL(10,2))
    slippage = Column(DECIMAL(10,3))
    trade_time = Column(DateTime)
    strategy_name = Column(String(50))
    order_status = Column(String(20))

class RiskEventLog(Base):
    __tablename__ = 'risk_event_log'
    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(64), unique=True)
    event_type = Column(String(50))
    trigger_value = Column(DECIMAL(15,4))
    threshold = Column(DECIMAL(15,4))
    event_time = Column(DateTime)
    action_taken = Column(String(100))
    alert_sent = Column(Integer, default=0)

class BacktestPerformance(Base):
    __tablename__ = 'backtest_performance'
    id = Column(Integer, primary_key=True, autoincrement=True)
    test_id = Column(String(64), unique=True)
    start_date = Column(Date)
    end_date = Column(Date)
    initial_capital = Column(DECIMAL(15,2))
    final_capital = Column(DECIMAL(15,2))
    total_return = Column(DECIMAL(10,4))
    annual_return = Column(DECIMAL(10,4))
    max_drawdown = Column(DECIMAL(10,4))
    sharpe_ratio = Column(DECIMAL(10,4))
    win_rate = Column(DECIMAL(10,4))
    profit_loss_ratio = Column(DECIMAL(10,4))
    total_trades = Column(Integer)
    strategy_name = Column(String(50))

if __name__ == '__main__':
    # MySQL连接格式：mysql+pymysql://user:password@host:port/dbname
    db_url = os.getenv('DATABASE_URL', 'mysql+pymysql://root:123456@localhost:3306/ai_quant_trading')
    engine = create_engine(db_url, echo=False)
    Base.metadata.create_all(engine)
    print(f"数据库初始化完成！连接地址：{db_url}")