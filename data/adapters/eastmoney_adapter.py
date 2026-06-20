# data/adapters/eastmoney_adapter.py 中的调用
from data.storage import storage

class EastmoneyAdapter(BaseAdapter):
    
    def fetch_and_save(self, trade_date=None):
        """获取涨停列表并直接存储"""
        records = self._fetch_limit_up_list(trade_date)
        if records:
            count = storage.save_limit_up_list(records)
            logger.info(f"东方财富：获取并保存 {count} 条涨停记录")
        return records