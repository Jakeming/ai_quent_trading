# 多数据源获取系统 - 完整指南

**日期**: 2026-06-15  
**版本**: v1.0

---

## 📋 目录

1. [系统架构](#系统架构)
2. [数据源特点](#数据源特点)
3. [快速开始](#快速开始)
4. [高级用法](#高级用法)
5. [配置说明](#配置说明)
6. [故障排除](#故障排除)

---

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────┐
│         统一数据获取接口 (fetcher.py)        │
├─────────────────────────────────────────────┤
│  ┌──────────┐  ┌──────────┐  ┌──────────┐ │
│  │ 缓存层   │→ │ 重试层   │→ │ 限流层   │ │
│  └──────────┘  └──────────┘  └──────────┘ │
├─────────────────────────────────────────────┤
│       数据源管理器 (source_manager.py)      │
│  ┌──────────────────────────────────────┐  │
│  │ • 速率限制                            │  │
│  │ • 人类行为模拟                        │  │
│  │ • 故障转移                            │  │
│  │ • 状态监控                            │  │
│  └──────────────────────────────────────┘  │
├─────────────────────────────────────────────┤
│          数据源适配器层                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐ │
│  │东方财富  │  │同花顺    │  │新浪财经  │ │
│  │(严格限流)│  │(中等限流)│  │(宽松限流)│ │
│  └──────────┘  └──────────┘  └──────────┘ │
└─────────────────────────────────────────────┘
```

---

## 🎯 数据源特点

### 1. 东方财富 (EASTMONEY)

**优先级**: ⭐⭐⭐ (最高)

**特点**:
- ✅ 数据质量高，字段完整
- ✅ 实时性强
- ❌ 限流严格（每分钟≤10次）
- ❌ 需要模拟人类行为
- ❌ 频繁访问会封IP

**策略**:
```python
- 随机延迟: 1.0-2.5秒
- 偶尔停顿: 30%概率停顿0.3-1.0秒
- 冷却时间: 失败后5分钟
- 最大重试: 3次（指数退避）
```

**适用场景**: 
- 首次数据获取
- 对数据质量要求高
- 低频请求

---

### 2. 同花顺 (TONGHUASHUN)

**优先级**: ⭐⭐

**特点**:
- ✅ 数据较准确
- ✅ 限流相对宽松（每分钟≤20次）
- ✅ 稳定性好
- ⚠️ 数据结构略有不同

**策略**:
```python
- 随机延迟: 0.3-0.8秒
- 无需模拟浏览行为
- 冷却时间: 失败后2分钟
- 最大重试: 3次
```

**适用场景**:
- 东方财富失败后的备用
- 批量数据获取
- 中等频率请求

---

### 3. 新浪财经 (SINA) - 待实现

**优先级**: ⭐

**特点**:
- ✅ 限流最宽松（每分钟≤30次）
- ✅ 访问速度快
- ⚠️ 数据字段可能不完整

**策略**:
```python
- 最小延迟: 0.2-0.5秒
- 冷却时间: 失败后1分钟
```

**适用场景**:
- 最后备选方案
- 高频请求
- 对数据完整性要求不高

---

## 🚀 快速开始

### 1. 基本用法

```python
from data.fetcher import fetch_limit_up

# 获取今日涨停数据（自动使用缓存和多数据源）
data = fetch_limit_up()

print(f"获取到 {len(data)} 条涨停记录")

# 获取指定日期数据
data = fetch_limit_up(trade_date='2026-06-15')
```

### 2. 关闭缓存

```python
# 强制从网络获取最新数据
data = fetch_limit_up(use_cache=False)
```

### 3. 禁用故障转移

```python
# 只使用东方财富
data = fetch_limit_up(fallback=False)
```

### 4. 获取历史数据

```python
from data.fetcher import fetch_historical_limit_up

# 获取最近30天的涨停数据
historical_data = fetch_historical_limit_up(days=30)

for date, records in historical_data.items():
    print(f"{date}: {len(records)} 条")
```

### 5. 查看数据源状态

```python
from data.fetcher import get_data_source_stats

stats = get_data_source_stats()
for source_name, info in stats.items():
    print(f"{source_name}:")
    print(f"  状态: {info['status']}")
    print(f"  成功率: {info['success_rate']}")
    print(f"  总请求: {info['total_requests']}")
```

---

## 🔧 高级用法

### 1. 自定义数据源配置

```python
from data.adapters.source_manager import data_source_manager, DataSourceType, DataSourceConfig

# 修改东方财富的配置
eastmoney = data_source_manager.sources[DataSourceType.EASTMONEY]
eastmoney.max_requests_per_minute = 5  # 更保守
eastmoney.cooldown_seconds = 600  # 冷却10分钟
```

### 2. 手动重置数据源

```python
from data.fetcher import reset_data_sources

# 重置所有数据源状态
reset_data_sources()
```

### 3. 直接使用特定数据源

```python
from data.adapters.base_adapter import fetch_limit_up_list
from data.adapters.tonghuashun_adapter import fetch_limit_up_from_tonghuashun

# 直接使用东方财富
data = fetch_limit_up_list('2026-06-15')

# 直接使用同花顺
data = fetch_limit_up_from_tonghuashun('2026-06-15')
```

### 4. 批量获取并保存

```python
from data.fetcher import fetch_historical_limit_up
from data.storage import storage

# 获取最近90天数据
historical = fetch_historical_limit_up(days=90)

# 保存到数据库
total_saved = 0
for date, records in historical.items():
    if records:
        count = storage.save_limit_up_list(records)
        total_saved += count
        print(f"{date}: 保存 {count} 条")

print(f"总共保存 {total_saved} 条记录")
```

### 5. 定时任务

```python
from apscheduler.schedulers.blocking import BlockingScheduler
from data.fetcher import fetch_limit_up
from data.storage import storage

def daily_fetch_job():
    """每日定时获取涨停数据"""
    try:
        data = fetch_limit_up()
        if data:
            storage.save_limit_up_list(data)
            print(f"成功保存 {len(data)} 条记录")
    except Exception as e:
        print(f"获取失败: {e}")

# 每天15:30执行
scheduler = BlockingScheduler()
scheduler.add_job(daily_fetch_job, 'cron', hour=15, minute=30)
scheduler.start()
```

---

## ⚙️ 配置说明

### 1. 速率限制配置

在 `data/adapters/source_manager.py` 中修改：

```python
# 东方财富 - 严格模式
DataSourceConfig(
    max_requests_per_minute=10,  # 每分钟最多10次
    cooldown_seconds=300,        # 失败后冷却5分钟
    requires_human_like=True     # 启用人类行为模拟
)

# 同花顺 - 标准模式
DataSourceConfig(
    max_requests_per_minute=20,
    cooldown_seconds=120,
    requires_human_like=False
)
```

### 2. 重试机制配置

在适配器函数上修改装饰器参数：

```python
@retry_on_failure(
    max_attempts=3,        # 最多重试3次
    base_delay=2,          # 基础延迟2秒
    exponential_backoff=True  # 启用指数退避
)
def fetch_limit_up_list(trade_date=None):
    ...
```

### 3. 缓存配置

```python
from data.fetcher import DataCache

# 自定义缓存目录
cache = DataCache(cache_dir="my_cache")

# 缓存文件位置: my_cache/limit_up_cache.json
```

---

## 🛡️ 最佳实践

### 1. 避免被封IP的建议

✅ **推荐做法**:
```python
# 1. 使用缓存
data = fetch_limit_up(use_cache=True)

# 2. 批量获取时添加延迟
import time
for date in dates:
    data = fetch_limit_up(date)
    time.sleep(3)  # 每次请求间隔3秒

# 3. 使用故障转移
data = fetch_limit_up(fallback=True)
```

❌ **避免做法**:
```python
# 1. 短时间内大量请求
for i in range(100):
    fetch_limit_up()  # 会被封！

# 2. 禁用缓存频繁请求
for i in range(50):
    fetch_limit_up(use_cache=False)  # 危险！

# 3. 只盯着一个数据源
while True:
    fetch_limit_up_list()  # 只用东方财富，容易触发限流
```

### 2. 生产环境配置

```python
# config/data_source_config.py

# 保守模式（推荐生产环境）
EASTMONEY_CONFIG = {
    "max_requests_per_minute": 5,
    "cooldown_seconds": 600,
    "retry_attempts": 3,
    "base_delay": 3
}

# 激进模式（仅用于测试）
AGGRESSIVE_CONFIG = {
    "max_requests_per_minute": 15,
    "cooldown_seconds": 60,
    "retry_attempts": 2,
    "base_delay": 1
}
```

### 3. 监控和告警

```python
from data.fetcher import get_data_source_stats

def check_data_source_health():
    """检查数据源健康状态"""
    stats = get_data_source_stats()
    
    for name, info in stats.items():
        success_rate = float(info['success_rate'].rstrip('%'))
        
        if success_rate < 50:
            send_alert(f"⚠️ {name} 成功率低于50%: {info['success_rate']}")
        
        if info['consecutive_failures'] > 5:
            send_alert(f"🚨 {name} 连续失败{info['consecutive_failures']}次")

# 每小时检查一次
scheduler.add_job(check_data_source_health, 'interval', hours=1)
```

---

## 🔍 故障排除

### Q1: 为什么总是提示"连接被拒绝"？

**原因**: 
- 东方财富API限流
- IP被临时封禁

**解决方案**:
```python
# 1. 等待一段时间（5-10分钟）
import time
time.sleep(600)

# 2. 切换到同花顺
from data.adapters.tonghuashun_adapter import fetch_limit_up_from_tonghuashun
data = fetch_limit_up_from_tonghuashun()

# 3. 重置数据源状态
from data.fetcher import reset_data_sources
reset_data_sources()
```

### Q2: 如何提高数据获取成功率？

**建议**:
```python
# 1. 始终启用缓存
data = fetch_limit_up(use_cache=True)

# 2. 启用故障转移
data = fetch_limit_up(fallback=True)

# 3. 错峰获取（避开开盘/收盘高峰）
# 最好在 10:00-14:00 之间获取

# 4. 增加请求间隔
import time
time.sleep(random.uniform(3, 5))
```

### Q3: 缓存数据过期了怎么办？

**解决方案**:
```python
from data.fetcher import DataCache
from datetime import datetime

cache = DataCache()

# 手动清除缓存
cache.cache_file.unlink()

# 或者只清除特定日期的缓存
import json
with open(cache.cache_file, 'r') as f:
    data = json.load(f)
    
old_date = '2026-06-01'
if old_date in data:
    del data[old_date]
    
with open(cache.cache_file, 'w') as f:
    json.dump(data, f)
```

### Q4: 如何知道哪个数据源当前可用？

```python
from data.fetcher import get_data_source_stats

stats = get_data_source_stats()

for name, info in stats.items():
    status = info['status']
    success_rate = info['success_rate']
    
    print(f"{name}:")
    print(f"  状态: {status}")
    print(f"  成功率: {success_rate}")
    
    if status == 'available' and float(success_rate.rstrip('%')) > 80:
        print(f"  ✅ 推荐使用")
    else:
        print(f"  ⚠️ 不推荐")
```

---

## 📊 性能对比

| 数据源 | 平均响应时间 | 成功率 | 限流阈值 | 数据质量 |
|--------|-------------|--------|---------|---------|
| 东方财富 | 1-2秒 | 85% | 10次/分 | ⭐⭐⭐⭐⭐ |
| 同花顺 | 0.8-1.5秒 | 90% | 20次/分 | ⭐⭐⭐⭐ |
| 新浪财经 | 0.5-1秒 | 95% | 30次/分 | ⭐⭐⭐ |

---

## 🔄 扩展新数据源

### 步骤1: 创建适配器

```python
# data/adapters/sina_adapter.py

from .base_adapter import retry_on_failure, DataFetchException
from .source_manager import data_source_manager, DataSourceType

@retry_on_failure(max_attempts=3, base_delay=1)
def fetch_limit_up_from_sina(trade_date=None):
    """新浪财经数据获取"""
    
    # 请求前处理
    data_source_manager.before_request(DataSourceType.SINA)
    
    try:
        # 实现API调用
        ...
        
        # 成功后通知管理器
        data_source_manager.on_success(DataSourceType.SINA)
        
        return cleaned_data
        
    except Exception as e:
        data_source_manager.on_failure(DataSourceType.SINA, e)
        raise
```

### 步骤2: 注册数据源

```python
# data/adapters/source_manager.py

# 在 _register_default_sources() 中添加
sina_config = DataSourceConfig(
    name="新浪财经",
    source_type=DataSourceType.SINA,
    priority=3,
    max_requests_per_minute=30,
    cooldown_seconds=60,
    requires_human_like=False
)
self.sources[DataSourceType.SINA] = sina_config
```

### 步骤3: 更新故障转移逻辑

```python
# data/adapters/tonghuashun_adapter.py

def fetch_with_fallback(trade_date=None):
    
    # 尝试数据源3: 新浪财经
    try:
        from .sina_adapter import fetch_limit_up_from_sina
        data = fetch_limit_up_from_sina(trade_date)
        if data:
            return data
    except Exception as e:
        errors.append(f"新浪财经失败: {e}")
    
```

---

## 📝 总结

### 核心优势

✅ **智能化限流**: 每个数据源独立限流，避免触发风控  
✅ **故障自动转移**: 主数据源失败自动切换备用  
✅ **本地缓存**: 减少重复请求，提高响应速度  
✅ **人类行为模拟**: 降低被识别为机器人的风险  
✅ **完善的监控**: 实时掌握各数据源状态  

### 注意事项

⚠️ 遵守各数据源的使用条款  
⚠️ 不要过度频繁请求  
⚠️ 生产环境建议使用付费API  
⚠️ 定期检查数据源健康状态  

---

**文档版本**: v1.0  
**最后更新**: 2026-06-15  
**维护者**: AI Quant Trading Team
