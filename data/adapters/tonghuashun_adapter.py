"""
同花顺数据源适配器
特点：
- API相对稳定
- 限流较宽松
- 数据结构与东方财富略有不同
"""
import requests
import time
import random
from datetime import datetime
from loguru import logger
from .base_adapter import DataFetchException, retry_on_failure


@retry_on_failure(max_attempts=3, base_delay=2, exponential_backoff=True)
def fetch_limit_up_from_tonghuashun(trade_date=None):
    """
    从同花顺获取涨停数据
    
    同花顺数据中心API特点：
    - 请求频率限制相对宽松（每分钟20-30次）
    - 不需要严格的模拟人类行为
    - 数据格式略有不同
    
    :param trade_date: 日期字符串 '2024-06-14'，默认今日
    :return: 清洗后的字典列表
    """
    from .source_manager import data_source_manager, DataSourceType
    
    # 请求前处理（限流等）
    data_source_manager.before_request(DataSourceType.TONGHUASHUN)
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "http://data.10jqka.com.cn/",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9"
    }
    
    # 同花顺涨停池API
    url = "http://api.10jqka.com.cn/v1/stock/limitup/pool"
    
    params = {
        "date": trade_date or datetime.now().strftime("%Y%m%d"),
        "page": "1",
        "limit": "100",
        "sort": "rise_speed",
        "order": "desc"
    }
    
    logger.info("开始从同花顺获取涨停数据...")
    
    try:
        # 添加小幅延迟
        time.sleep(random.uniform(0.3, 0.8))
        
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        
        logger.debug(f"同花顺API响应状态码: {resp.status_code}")
        
        # 解析同花顺返回的数据结构
        stock_list = data.get("data", {}).get("items", [])
        
        if not stock_list:
            logger.warning("同花顺未返回涨停数据")
            return []
        
        logger.info(f"同花顺原始数据条数: {len(stock_list)}")
        
        cleaned = []
        for item in stock_list:
            # 同花顺数据结构可能不同，需要根据实际API调整
            try:
                record = {
                    "stock_code": str(item.get("code", "")).zfill(6),
                    "stock_name": item.get("name", ""),
                    "limit_up_date": trade_date or datetime.now().strftime("%Y-%m-%d"),
                    "continuous_limit_up": int(item.get("continuous_limit_up", 0) or 0),
                    "first_limit_up_time": _parse_ths_time(item.get("first_limit_time")),
                    "last_limit_up_time": _parse_ths_time(item.get("last_limit_time")),
                    "limit_up_open_times": int(item.get("open_count", 0) or 0),
                    "turnover_rate": round(float(item.get("turnover_rate", 0) or 0), 2),
                    "volume_ratio": round(float(item.get("volume_ratio", 0) or 0), 2),
                    "market_cap": round(float(item.get("market_cap", 0) or 0) / 1e8, 2),
                    "reason": item.get("reason", "") or "",
                    "is_st": 1 if "ST" in item.get("name", "") else 0,
                    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                
                # 只保留涨停股
                if float(item.get("change_pct", 0) or 0) >= 9.5:
                    cleaned.append(record)
                    
            except Exception as e:
                logger.warning(f"解析单条数据失败: {e}, 数据: {item}")
                continue
        
        logger.success(f"同花顺成功清洗数据: {len(cleaned)} 条涨停记录")
        
        # 请求成功
        data_source_manager.on_success(DataSourceType.TONGHUASHUN)
        
        return cleaned
        
    except requests.exceptions.ConnectionError as e:
        data_source_manager.on_failure(DataSourceType.TONGHUASHUN, e)
        logger.error(f"同花顺网络连接错误: {e}")
        raise
    except requests.exceptions.Timeout as e:
        data_source_manager.on_failure(DataSourceType.TONGHUASHUN, e)
        logger.error(f"同花顺请求超时: {e}")
        raise
    except requests.exceptions.HTTPError as e:
        data_source_manager.on_failure(DataSourceType.TONGHUASHUN, e)
        logger.error(f"同花顺HTTP错误: {e}")
        raise
    except Exception as e:
        data_source_manager.on_failure(DataSourceType.TONGHUASHUN, e)
        logger.error(f"同花顺数据解析错误: {e}")
        raise DataFetchException(f"同花顺涨停列表抓取失败: {str(e)}")


def _parse_ths_time(time_str):
    """
    解析同花顺时间格式
    可能是 "093000" 或 "09:30:00" 等格式
    """
    if not time_str:
        return None
    
    time_str = str(time_str).strip()
    
    # 如果已经是 HH:MM:SS 格式
    if ':' in time_str:
        return time_str
    
    # 如果是 HHMMSS 格式
    if len(time_str) == 6 and time_str.isdigit():
        return f"{time_str[:2]}:{time_str[2:4]}:{time_str[4:6]}"
    
    return None


def fetch_with_fallback(trade_date=None):
    """
    带故障转移的数据获取
    
    优先使用东方财富，失败后切换到同花顺
    """
    from .base_adapter import fetch_limit_up_list
    from .source_manager import data_source_manager, DataSourceType
    
    errors = []
    
    # 尝试数据源1: 东方财富
    try:
        logger.info("尝试从东方财富获取数据...")
        data = fetch_limit_up_list(trade_date)
        if data:
            logger.success(f"东方财富成功获取 {len(data)} 条数据")
            return data
    except Exception as e:
        error_msg = f"东方财富失败: {e}"
        logger.warning(error_msg)
        errors.append(error_msg)
    
    # 尝试数据源2: 同花顺
    try:
        logger.info("切换到同花顺获取数据...")
        data = fetch_limit_up_from_tonghuashun(trade_date)
        if data:
            logger.success(f"同花顺成功获取 {len(data)} 条数据")
            return data
    except Exception as e:
        error_msg = f"同花顺失败: {e}"
        logger.warning(error_msg)
        errors.append(error_msg)
    
    # 所有数据源都失败
    error_summary = "; ".join(errors)
    raise DataFetchException(f"所有数据源均失败: {error_summary}")


if __name__ == "__main__":
    # 测试
    try:
        data = fetch_with_fallback()
        print(f"成功获取 {len(data)} 条涨停数据")
        if data:
            print(f"示例: {data[0]}")
    except Exception as e:
        print(f"失败: {e}")
