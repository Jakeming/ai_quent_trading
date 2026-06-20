# 数据获取模块 - 快速使用指南

## 🚀 快速开始

### 1. 基本用法

```python
from data.adapters.base_adapter import fetch_limit_up_list

# 获取今日涨停数据
data = fetch_limit_up_list()

# 获取指定日期涨停数据
data = fetch_limit_up_list(trade_date='2026-06-15')

print(f"获取到 {len(data)} 条涨停记录")
```

### 2. 运行测试

```bash
# 完整测试（带重试机制）
python scripts/test_data_fetcher.py

# 数据库测试
python scripts/test_database.py

# 数据库初始化
python scripts/init_database.py
```

---

## ⚙️ 配置说明

### 重试机制参数

在 `data/adapters/base_adapter.py` 中修改：

```python
@retry_on_failure(
    max_attempts=3,        # 最大重试次数
    base_delay=2,          # 基础延迟时间（秒）
    exponential_backoff=True  # 启用指数退避
)
def fetch_limit_up_list(trade_date=None):
    ...
```

**推荐配置**:
- **正常模式**: `max_attempts=3, base_delay=2`
- **保守模式**: `max_attempts=5, base_delay=5`
- **激进模式**: `max_attempts=2, base_delay=1`

### 日志级别

在代码顶部设置日志级别：

```python
from loguru import logger
import sys

# 设置日志级别
logger.remove()  # 移除默认handler
logger.add(sys.stderr, level="INFO")  # 输出到控制台
logger.add("logs/data_fetch_{time}.log", level="DEBUG")  # 输出到文件
```

---

## 🔧 常见问题

### Q1: 为什么总是连接失败？

**可能原因**:
1. 非交易时间（周末/节假日）
2. API限流（请求太频繁）
3. 网络问题

**解决方案**:
```python
# 1. 检查是否为交易日
from datetime import datetime
import calendar

today = datetime.now()
if today.weekday() >= 5:  # 周六或周日
    print("今天不是交易日")

# 2. 增加请求间隔
import time
time.sleep(10)  # 等待10秒再试

# 3. 使用备用数据源（待实现）
# from data.adapters.tonghuashun_adapter import fetch_from_tonghuashun
```

### Q2: 如何避免被限流？

**最佳实践**:
```python
import time
import random

# 方法1: 随机延迟
def safe_fetch():
    time.sleep(random.uniform(2, 5))  # 随机等待2-5秒
    return fetch_limit_up_list()

# 方法2: 缓存结果
from functools import lru_cache

@lru_cache(maxsize=1)
def cached_fetch(date_str):
    return fetch_limit_up_list(date_str)

# 方法3: 定时任务（每天只获取一次）
from apscheduler.schedulers.blocking import BlockingScheduler

scheduler = BlockingScheduler()
scheduler.add_job(fetch_and_save, 'cron', hour=15, minute=30)  # 每天15:30
scheduler.start()
```

### Q3: 如何查看详细的错误信息？

**启用DEBUG日志**:
```python
from loguru import logger
logger.level("DEBUG")

# 或者在调用时捕获异常
try:
    data = fetch_limit_up_list()
except Exception as e:
    logger.exception(f"详细错误: {e}")
```

### Q4: 数据格式是什么样的？

**返回数据结构**:
```python
[
    {
        "stock_code": "000001",           # 股票代码（6位）
        "stock_name": "平安银行",          # 股票名称
        "limit_up_date": "2026-06-15",    # 涨停日期
        "continuous_limit_up": 1,         # 连续涨停次数
        "first_limit_up_time": "09:30:00", # 首次封板时间
        "last_limit_up_time": "15:00:00",  # 最后封板时间
        "limit_up_open_times": 0,         # 开板次数
        "turnover_rate": 5.5,             # 换手率(%)
        "volume_ratio": 2.0,              # 量比
        "market_cap": 100.5,              # 流通市值(亿元)
        "reason": "业绩超预期",            # 涨停原因
        "is_st": 0,                       # 是否ST股
        "created_at": "2026-06-15 15:30:00"
    },
    ...
]
```

---

## 📊 性能优化建议

### 1. 批量获取历史数据

```python
from datetime import datetime, timedelta

def fetch_historical_data(days=30):
    """获取最近N天的涨停数据"""
    all_data = {}
    
    for i in range(days):
        date = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
        
        # 跳过周末
        if datetime.strptime(date, '%Y-%m-%d').weekday() >= 5:
            continue
        
        try:
            data = fetch_limit_up_list(trade_date=date)
            all_data[date] = data
            print(f"{date}: {len(data)} 条")
            
            # 重要：添加延迟避免限流
            time.sleep(3)
            
        except Exception as e:
            print(f"{date}: 失败 - {e}")
    
    return all_data
```

### 2. 并行获取（谨慎使用）

```python
from concurrent.futures import ThreadPoolExecutor, as_completed

def fetch_multiple_dates(dates):
    """并行获取多个日期的数据"""
    results = {}
    
    with ThreadPoolExecutor(max_workers=3) as executor:
        future_to_date = {
            executor.submit(fetch_limit_up_list, date): date 
            for date in dates
        }
        
        for future in as_completed(future_to_date):
            date = future_to_date[future]
            try:
                data = future.result()
                results[date] = data
            except Exception as e:
                print(f"{date} 失败: {e}")
    
    return results
```

⚠️ **注意**: 并行请求更容易触发限流，建议配合代理池使用。

---

## 🛡️ 错误处理最佳实践

### 标准模板

```python
from data.adapters.base_adapter import fetch_limit_up_list, DataFetchException
from loguru import logger

def robust_fetch(trade_date=None):
    """健壮的數據獲取函數"""
    max_retries = 3
    
    for attempt in range(1, max_retries + 1):
        try:
            logger.info(f"尝试获取数据 (第{attempt}次)...")
            data = fetch_limit_up_list(trade_date)
            
            if not data:
                logger.warning("未获取到数据")
                return []
            
            logger.success(f"成功获取 {len(data)} 条数据")
            return data
            
        except DataFetchException as e:
            logger.error(f"数据获取失败: {e}")
            
            if attempt < max_retries:
                wait_time = 5 * attempt
                logger.info(f"等待 {wait_time} 秒后重试...")
                time.sleep(wait_time)
            else:
                logger.error("达到最大重试次数")
                raise
    
    return []
```

---

## 📝 示例代码

### 示例1: 每日自动获取并保存

```python
from data.adapters.base_adapter import fetch_limit_up_list
from data.storage import storage
from datetime import datetime

def daily_fetch_and_save():
    """每日自动获取并保存涨停数据"""
    try:
        # 获取数据
        data = fetch_limit_up_list()
        
        if not data:
            print("今日无涨停数据")
            return
        
        # 保存到数据库
        count = storage.save_limit_up_list(data)
        print(f"成功保存 {count} 条记录")
        
    except Exception as e:
        print(f"获取失败: {e}")
        # 发送告警邮件/消息
        send_alert(f"数据获取失败: {e}")

# 使用APScheduler定时执行
from apscheduler.schedulers.blocking import BlockingScheduler

scheduler = BlockingScheduler()
scheduler.add_job(daily_fetch_and_save, 'cron', hour=15, minute=30)
print("启动定时任务，每天15:30执行...")
scheduler.start()
```

### 示例2: 查询特定股票的涨停历史

```python
from data.storage import storage
from data_storage.init_db import StockLimitUp

def get_stock_limit_up_history(stock_code, days=30):
    """查询股票最近N天的涨停记录"""
    session = storage.get_session()
    
    from datetime import datetime, timedelta
    start_date = datetime.now().date() - timedelta(days=days)
    
    records = session.query(StockLimitUp).filter(
        StockLimitUp.stock_code == stock_code,
        StockLimitUp.limit_up_date >= start_date
    ).order_by(StockLimitUp.limit_up_date.desc()).all()
    
    session.close()
    
    return records

# 使用
history = get_stock_limit_up_history('000001', days=90)
for record in history:
    print(f"{record.limit_up_date}: {record.continuous_limit_up}连板")
```

---

## 🔗 相关文档

- [数据获取优化报告](DATA_FETCH_OPTIMIZATION.md)
- [项目实施进度](../IMPLEMENTATION_PROGRESS.md)
- [数据库设计](../data_storage/init_db.sql)

---

**最后更新**: 2026-06-15  
**维护者**: AI Quant Trading Team
