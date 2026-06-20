# data/storage.py
"""
数据持久化层
所有数据库读写操作的唯一入口
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv
from data_storage.init_db import (
    StockLimitUp,
    AIAnalysisResult,
    TradeRecord,
    RiskEventLog,
    BacktestPerformance
)
from loguru import logger

load_dotenv()


class DataStorage:
    """数据库操作封装"""
    
    def __init__(self):
        db_url = os.getenv('DATABASE_URL', 'mysql+pymysql://root:password@localhost:3306/quant_trading')
        self.engine = create_engine(db_url, echo=False, pool_pre_ping=True)
        self.Session = sessionmaker(bind=self.engine)
    
    def get_session(self):
        """获取数据库会话"""
        return self.Session()
    
    def save_limit_up_list(self, records: list) -> int:
        """
        批量保存涨停股票列表
        存在则更新，不存在则插入
        :param records: 字典列表，每个字典对应一条涨停记录
        :return: 成功保存的记录数
        """
        session = self.get_session()
        saved_count = 0
        try:
            for rec in records:
                obj = StockLimitUp(**rec)
                session.merge(obj)  # merge: 存在则更新，不存在则插入
                saved_count += 1
            session.commit()
            logger.info(f"涨停数据保存成功，共 {saved_count} 条")
        except Exception as e:
            session.rollback()
            logger.error(f"涨停数据保存失败: {e}")
            raise
        finally:
            session.close()
        return saved_count
    
    def save_analysis_result(self, record: dict):
        """保存AI分析结果"""
        session = self.get_session()
        try:
            obj = AIAnalysisResult(**record)
            session.add(obj)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"AI分析结果保存失败: {e}")
            raise
        finally:
            session.close()
    
    def save_trade_record(self, record: dict):
        """保存交易记录"""
        session = self.get_session()
        try:
            obj = TradeRecord(**record)
            session.add(obj)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"交易记录保存失败: {e}")
            raise
        finally:
            session.close()
    
    def save_risk_event(self, record: dict):
        """保存风控事件"""
        session = self.get_session()
        try:
            obj = RiskEventLog(**record)
            session.add(obj)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"风控事件保存失败: {e}")
            raise
        finally:
            session.close()
    
    def save_backtest_result(self, record: dict):
        """保存回测绩效"""
        session = self.get_session()
        try:
            obj = BacktestPerformance(**record)
            session.add(obj)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"回测结果保存失败: {e}")
            raise
        finally:
            session.close()


# 全局单例
storage = DataStorage()