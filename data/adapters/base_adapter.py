import requests
import time
import random
from datetime import datetime
from functools import wraps
from loguru import logger

class DataFetchException(Exception):
    """数据获取异常"""
    pass

def retry_on_failure(max_attempts=3, base_delay=2, exponential_backoff=True):
    """
    重试装饰器
    :param max_attempts: 最大重试次数
    :param base_delay: 基础延迟时间（秒）
    :param exponential_backoff: 是否使用指数退避
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except (requests.exceptions.ConnectionError,
                        requests.exceptions.Timeout,
                        requests.exceptions.HTTPError) as e:
                    last_exception = e
                    if attempt < max_attempts:
                        if exponential_backoff:
                            # 指数退避 + 随机抖动
                            delay = base_delay * (2 ** (attempt - 1)) + random.uniform(0, 1)
                        else:
                            delay = base_delay
                        logger.warning(f"请求失败 (尝试 {attempt}/{max_attempts}): {e}")
                        logger.info(f"等待 {delay:.2f} 秒后重试...")
                        time.sleep(delay)
                    else:
                        logger.error(f"达到最大重试次数 ({max_attempts})，最后一次错误: {e}")
            raise DataFetchException(f"经过 {max_attempts} 次尝试后仍然失败: {last_exception}")
        return wrapper
    return decorator

@retry_on_failure(max_attempts=3, base_delay=2, exponential_backoff=True)
def fetch_limit_up_list(trade_date=None):
    """
    获取指定交易日涨停列表
    :param trade_date: 日期字符串 '2024-06-14'，默认今日
    :return: 清洗后的字典列表
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://quote.eastmoney.com/",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"
    }
    
    url = "https://push2.eastmoney.com/api/qt/clist/get"
    params = {
        "pn": "1",
        "pz": "200",
        "po": "1",
        "np": "1",
        "ut": "bd1d9ddb04089700cf9c27f6f7426281",
        "fltt": "2",
        "invt": "2",
        "fid": "f3",
        "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23",
        "fields": "f12,f14,f2,f3,f62,f184,f66,f69,f72,f75,f78,f81,f84,f87,f204,f205,f124,f18"
    }
    
    logger.info("开始从东方财富获取涨停数据...")
    
    try:
        # 添加随机延迟避免频繁请求
        time.sleep(random.uniform(0.5, 1.5))
        
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        
        logger.debug(f"API响应状态码: {resp.status_code}")
        
        if data.get("rc") != 0:
            error_msg = f"接口返回错误码: {data.get('rc', 'unknown')}"
            logger.error(error_msg)
            raise Exception(error_msg)
            
        stock_list = data.get("data", {}).get("diff", [])
        if not stock_list:
            logger.warning("未获取到涨停数据（可能不是交易日或API无数据）")
            return []
        
        logger.info(f"原始数据条数: {len(stock_list)}")
        
        cleaned = []
        for item in stock_list:
            # 过滤：只要涨停股（涨跌幅 > 9.5% 考虑主板/创业板差异）
            pct_chg = item.get("f3", 0)
            if pct_chg < 9.5:
                continue
                
            record = {
                "stock_code": str(item.get("f12", "")).zfill(6),
                "stock_name": item.get("f14", ""),
                "limit_up_date": trade_date or datetime.now().strftime("%Y-%m-%d"),
                "continuous_limit_up": int(item.get("f84", 0) or 0),
                "first_limit_up_time": _parse_time(item.get("f75")),
                "last_limit_up_time": _parse_time(item.get("f78")),
                "limit_up_open_times": int(item.get("f81", 0) or 0),
                "turnover_rate": round(float(item.get("f184", 0) or 0), 2),
                "volume_ratio": round(float(item.get("f66", 0) or 0), 2),
                "market_cap": round(float(item.get("f69", 0) or 0) / 1e8, 2),  # 转亿元
                "reason": item.get("f87", "") or "",
                "is_st": 1 if item.get("f204") == 1 else 0,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            cleaned.append(record)
        
        logger.success(f"成功清洗数据: {len(cleaned)} 条涨停记录")
        return cleaned
        
    except requests.exceptions.ConnectionError as e:
        logger.error(f"网络连接错误: {e}")
        raise
    except requests.exceptions.Timeout as e:
        logger.error(f"请求超时: {e}")
        raise
    except requests.exceptions.HTTPError as e:
        logger.error(f"HTTP错误: {e}, 状态码: {e.response.status_code if hasattr(e, 'response') else 'N/A'}")
        raise
    except Exception as e:
        logger.error(f"数据解析错误: {e}")
        raise DataFetchException(f"涨停列表抓取失败: {str(e)}")

def _parse_time(raw_val):
    """将 HHmmss 格式转为 HH:MM:SS"""
    if not raw_val or raw_val == "-":
        return None
    raw_str = str(raw_val).zfill(6)
    return f"{raw_str[:2]}:{raw_str[3:5]}:{raw_str[5:7]}"