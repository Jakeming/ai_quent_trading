"""
统一数据获取接口
提供简洁的API，自动处理多数据源、重试、缓存等
"""
from typing import List, Dict, Optional
from datetime import datetime, timedelta
import json
from pathlib import Path
from loguru import logger

from .adapters.source_manager import data_source_manager, DataSourceType
from .adapters.base_adapter import fetch_limit_up_list, DataFetchException
from .adapters.tonghuashun_adapter import fetch_with_fallback


class DataCache:
    """本地数据缓存"""
    
    def __init__(self, cache_dir: str = "data/cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.cache_dir / "limit_up_cache.json"
    
    def get(self, date_str: str) -> Optional[List[Dict]]:
        """从缓存获取数据"""
        if not self.cache_file.exists():
            return None
        
        try:
            with open(self.cache_file, 'r', encoding='utf-8') as f:
                cache = json.load(f)
                data = cache.get(date_str)
                
                if data:
                    logger.info(f"从缓存加载 {date_str} 的数据 ({len(data)} 条)")
                    return data
        except Exception as e:
            logger.warning(f"读取缓存失败: {e}")
        
        return None
    
    def set(self, date_str: str, data: List[Dict]):
        """保存数据到缓存"""
        cache = {}
        
        # 加载现有缓存
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    cache = json.load(f)
            except:
                cache = {}
        
        # 更新缓存
        cache[date_str] = data
        
        # 只保留最近30天的缓存
        cutoff_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        cache = {k: v for k, v in cache.items() if k >= cutoff_date}
        
        # 保存
        try:
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(cache, f, ensure_ascii=False, indent=2)
            logger.debug(f"数据已缓存到 {self.cache_file}")
        except Exception as e:
            logger.warning(f"保存缓存失败: {e}")


def fetch_limit_up(
    trade_date: str = None,
    use_cache: bool = True,
    fallback: bool = True
) -> List[Dict]:
    """
    统一的涨停数据获取接口
    
    :param trade_date: 交易日期，格式 'YYYY-MM-DD'，默认为今天
    :param use_cache: 是否使用缓存
    :param fallback: 是否启用故障转移（多数据源）
    :return: 涨停数据列表
    """
    
    # 默认使用今天
    if not trade_date:
        trade_date = datetime.now().strftime('%Y-%m-%d')
    
    logger.info(f"获取 {trade_date} 的涨停数据...")
    
    # 1. 尝试从缓存加载
    if use_cache:
        cache = DataCache()
        cached_data = cache.get(trade_date)
        if cached_data is not None:
            return cached_data
    
    # 2. 从网络获取
    try:
        if fallback:
            # 使用故障转移（多数据源）
            data = fetch_with_fallback(trade_date)
        else:
            # 仅使用东方财富
            data = fetch_limit_up_list(trade_date)
        
        # 3. 保存到缓存
        if use_cache and data:
            cache = DataCache()
            cache.set(trade_date, data)
        
        return data
        
    except DataFetchException as e:
        logger.error(f"数据获取失败: {e}")
        
        # 如果网络获取失败，尝试返回缓存（即使过期）
        if use_cache:
            cache = DataCache()
            cached_data = cache.get(trade_date)
            if cached_data:
                logger.warning("使用过期的缓存数据")
                return cached_data
        
        raise


def fetch_historical_limit_up(
    days: int = 30,
    use_cache: bool = True,
    fallback: bool = True
) -> Dict[str, List[Dict]]:
    """
    获取历史涨停数据
    
    :param days: 获取最近多少天的数据
    :param use_cache: 是否使用缓存
    :param fallback: 是否启用故障转移
    :return: {日期: 数据列表} 字典
    """
    
    all_data = {}
    
    for i in range(days):
        date = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
        
        # 跳过周末
        date_obj = datetime.strptime(date, '%Y-%m-%d')
        if date_obj.weekday() >= 5:  # 周六或周日
            logger.debug(f"{date} 是周末，跳过")
            continue
        
        try:
            logger.info(f"获取 {date} 的数据 ({i+1}/{days})...")
            data = fetch_limit_up(date, use_cache=use_cache, fallback=fallback)
            all_data[date] = data
            
            logger.info(f"{date}: {len(data)} 条涨停记录")
            
            # 重要：添加延迟避免限流
            import time
            time.sleep(3)
            
        except Exception as e:
            logger.error(f"{date} 获取失败: {e}")
            all_data[date] = []
    
    return all_data


def get_data_source_stats() -> Dict:
    """获取数据源统计信息"""
    return data_source_manager.get_source_stats()


def reset_data_sources():
    """重置所有数据源状态"""
    for source_type in DataSourceType:
        data_source_manager.reset_source(source_type)
    logger.info("所有数据源状态已重置")


if __name__ == "__main__":
    # 测试
    print("="*60)
    print("测试统一数据获取接口")
    print("="*60)
    
    # 测试1: 获取今日数据
    print("\n1. 获取今日涨停数据...")
    try:
        data = fetch_limit_up(use_cache=True, fallback=True)
        print(f"✓ 成功获取 {len(data)} 条数据")
        if data:
            print(f"示例: {data[0]['stock_code']} {data[0]['stock_name']}")
    except Exception as e:
        print(f"✗ 失败: {e}")
    
    # 测试2: 查看数据源统计
    print("\n2. 数据源统计:")
    stats = get_data_source_stats()
    for name, stat in stats.items():
        print(f"  {name}:")
        for key, value in stat.items():
            print(f"    {key}: {value}")
    
    print("\n" + "="*60)
