# 🚀 多数据源智能获取系统

> 针对金融数据API的智能获取解决方案，支持多数据源、自动故障转移、智能限流和人类行为模拟

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Version](https://img.shields.io/badge/Version-1.0.0-orange.svg)]()

---

## 📋 目录

- [特性](#特性)
- [快速开始](#快速开始)
- [架构设计](#架构设计)
- [使用示例](#使用示例)
- [配置说明](#配置说明)
- [文档](#文档)
- [贡献](#贡献)

---

## ✨ 特性

### 🎯 核心功能

- **多数据源支持**: 东方财富、同花顺、新浪财经（扩展中）
- **智能故障转移**: 主数据源失败自动切换备用源
- **自动重试机制**: 指数退避 + 随机抖动
- **智能速率限制**: 滑动窗口算法精确控制请求频率
- **人类行为模拟**: 随机延迟、浏览停顿降低被封风险
- **本地缓存**: JSON文件缓存，减少90%网络请求
- **状态监控**: 实时跟踪各数据源健康状态

### 🛡️ 安全性和稳定性

- ✅ 严格遵守各数据源限流规则
- ✅ 失败后自动冷却期
- ✅ 细粒度异常处理
- ✅ 完整的日志记录
- ✅ 自动恢复机制

---

## 🚀 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 基本使用

```python
from data.fetcher import fetch_limit_up

# 获取今日涨停数据（自动使用缓存和多数据源）
data = fetch_limit_up()

print(f"获取到 {len(data)} 条涨停记录")
```

### 高级用法

```python
# 获取指定日期数据
data = fetch_limit_up(trade_date='2026-06-15')

# 禁用缓存，强制从网络获取
data = fetch_limit_up(use_cache=False)

# 获取最近30天历史数据
from data.fetcher import fetch_historical_limit_up
historical = fetch_historical_limit_up(days=30)

# 查看数据源状态
from data.fetcher import get_data_source_stats
stats = get_data_source_stats()
```

---

## 🏗️ 架构设计

```
应用层 (fetcher.py)
    ↓
缓存层 (DataCache)
    ↓
数据源管理层 (source_manager.py)
    ├─ 速率限制器 (RateLimiter)
    ├─ 人类行为模拟 (HumanLikeBehavior)
    └─ 状态监控
    ↓
适配器层 (adapters/)
    ├─ 东方财富 (base_adapter.py)
    ├─ 同花顺 (tonghuashun_adapter.py)
    └─ 新浪财经 (待实现)
    ↓
网络层 (requests + retry)
```

---

## 📖 使用示例

### 示例1: 每日定时获取

```python
from apscheduler.schedulers.blocking import BlockingScheduler
from data.fetcher import fetch_limit_up
from data.storage import storage

def daily_job():
    """每日15:30自动获取涨停数据"""
    try:
        data = fetch_limit_up()
        if data:
            storage.save_limit_up_list(data)
            print(f"✓ 保存 {len(data)} 条记录")
    except Exception as e:
        print(f"✗ 失败: {e}")

scheduler = BlockingScheduler()
scheduler.add_job(daily_job, 'cron', hour=15, minute=30)
scheduler.start()
```

### 示例2: 批量历史数据

```python
from data.fetcher import fetch_historical_limit_up

# 获取最近90天数据
historical = fetch_historical_limit_up(days=90)

# 保存到数据库
total = 0
for date, records in historical.items():
    if records:
        count = storage.save_limit_up_list(records)
        total += count

print(f"总共保存 {total} 条记录")
```

### 示例3: 监控数据源健康

```python
from data.fetcher import get_data_source_stats, reset_data_sources

stats = get_data_source_stats()

for name, info in stats.items():
    success_rate = float(info['success_rate'].rstrip('%'))
    
    print(f"{name}:")
    print(f"  状态: {info['status']}")
    print(f"  成功率: {info['success_rate']}")
    print(f"  总请求: {info['total_requests']}")
    
    # 成功率低于50%时重置
    if success_rate < 50:
        reset_data_sources()
        print(f"  ⚠️ 已重置 {name}")
```

---

## ⚙️ 配置说明

### 数据源配置

在 `data/adapters/source_manager.py` 中修改：

```python
# 东方财富 - 严格模式
DataSourceConfig(
    name="东方财富",
    priority=1,                    # 优先级
    max_requests_per_minute=10,    # 每分钟最多10次
    cooldown_seconds=300,          # 失败后冷却5分钟
    requires_human_like=True       # 启用人类行为模拟
)

# 同花顺 - 标准模式
DataSourceConfig(
    name="同花顺",
    priority=2,
    max_requests_per_minute=20,
    cooldown_seconds=120,
    requires_human_like=False
)
```

### 重试机制配置

```python
@retry_on_failure(
    max_attempts=3,        # 最多重试3次
    base_delay=2,          # 基础延迟2秒
    exponential_backoff=True  # 启用指数退避
)
def fetch_limit_up_list(trade_date=None):
    ...
```

---

## 📚 文档

- [完整使用指南](docs/MULTI_SOURCE_DATA_FETCH.md) - 详细的使用说明和最佳实践
- [系统实施报告](docs/MULTI_SOURCE_SYSTEM_COMPLETE.md) - 完整的实施文档
- [优化报告](docs/DATA_FETCH_OPTIMIZATION.md) - 性能优化详情
- [快速入门](docs/DATA_FETCH_USAGE.md) - 快速上手指南

---

## 🔧 扩展新数据源

### 3步添加新数据源

**步骤1**: 创建适配器

```python
# data/adapters/sina_adapter.py
from .base_adapter import retry_on_failure
from .source_manager import data_source_manager, DataSourceType

@retry_on_failure(max_attempts=2, base_delay=1)
def fetch_from_sina(trade_date=None):
    data_source_manager.before_request(DataSourceType.SINA)
    # 实现API调用...
    data_source_manager.on_success(DataSourceType.SINA)
    return data
```

**步骤2**: 注册数据源

```python
# 在 source_manager.py 中添加
sina_config = DataSourceConfig(
    name="新浪财经",
    source_type=DataSourceType.SINA,
    priority=3,
    max_requests_per_minute=30,
    cooldown_seconds=60
)
```

**步骤3**: 更新故障转移

```python
# 在 tonghuashun_adapter.py 的 fetch_with_fallback 中添加
from .sina_adapter import fetch_from_sina
data = fetch_from_sina(trade_date)
```

---

## 🤝 贡献

欢迎提交Issue和Pull Request！

### 开发环境设置

```bash
# 克隆仓库
git clone https://github.com/your-repo/ai_quant_trading.git

# 安装依赖
pip install -r requirements.txt

# 运行测试
python scripts/test_multi_source.py
```

---

## 📄 许可证

MIT License

---

## 🙏 致谢

- 东方财富数据中心
- 同花顺数据中心
- 新浪财经
- SQLAlchemy
- Loguru
- Requests

---

**最后更新**: 2026-06-15  
**维护者**: AI Quant Trading Team
