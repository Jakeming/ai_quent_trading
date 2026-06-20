# 快速开始 - 5分钟搞定数据获取

**目标**: 让项目能够稳定获取涨停数据

---

## 🎯 当前问题

❌ 东方财富API频繁失败  
❌ 同花顺API返回空数据  
❌ 网络连接被拒绝  

---

## ✅ 解决方案（3步走）

### 第1步：选择方案

根据您的情况选择一种：

| 方案 | 适合人群 | 难度 | 费用 | 稳定性 |
|------|----------|------|------|--------|
| **fxyz API** | 短线交易者 | ⭐ 简单 | 免费/999元/年 | ⭐⭐⭐⭐⭐ |
| **mootdx** | 技术派 | ⭐⭐ 中等 | 完全免费 | ⭐⭐⭐⭐⭐ |
| **腾讯财经** | 学习者 | ⭐ 简单 | 完全免费 | ⭐⭐⭐ |

**推荐**: fxyz API（最稳定，数据最全）

---

### 第2步：配置（以fxyz为例）

#### A. 申请Token（2分钟）

1. 访问: http://www.fxyz.site/apply
2. 填写邮箱和基本信息
3. 立即获得Token

#### B. 修改代码（1分钟）

打开 `data/adapters/stable_sources.py`，找到第30行：

```python
token = "your_token_here"  # TODO: 用户需替换为自己的Token
```

替换为：

```python
token = "YOUR_ACTUAL_TOKEN_HERE"  # 粘贴您的Token
```

保存文件。

---

### 第3步：测试（1分钟）

运行测试脚本：

```bash
python scripts/test_stable_sources.py
```

**成功输出示例**：

```
============================================================
稳定数据源 - 完整测试
============================================================

============================================================
测试1: fxyz API
============================================================
2026-06-15 16:30:00.000 | INFO     | 开始从fxyz API获取2026-06-15涨停数据...
2026-06-15 16:30:01.500 | SUCCESS  | fxyz API成功获取 85 条涨停记录
[OK] 成功获取 85 条涨停记录

1. 600519 贵州茅台
   涨跌幅: 10.0%
   换手率: 1.2%
   连续涨停: 2天
   涨停原因: 白酒板块走强

============================================================
测试总结
============================================================
[OK] 通过 fxyz API
[OK] 通过 mootdx
[OK] 通过 腾讯财经
[OK] 通过 自动选择

总计: 4/4 通过

[SUCCESS] 所有测试通过！
```

---

## 🚀 集成到项目

### 方法1: 修改统一接口（推荐）

编辑 `data/fetcher.py`，在文件顶部添加：

```python
from .adapters.stable_sources import fetch_limit_up_stable
```

然后修改 `fetch_limit_up` 函数（约第80行）：

```python
def fetch_limit_up(trade_date=None, use_cache=True, fallback=True):
    """
    统一涨停数据获取接口（使用稳定数据源）
    
    :param trade_date: 交易日期 'YYYY-MM-DD'
    :param use_cache: 是否使用缓存
    :param fallback: 是否启用故障转移
    :return: 涨停股票列表
    """
    logger.info(f"获取 {trade_date or '今日'} 的涨停数据...")
    
    # 检查缓存
    if use_cache and not trade_date:
        cached_data = cache.get(datetime.now().strftime('%Y-%m-%d'))
        if cached_data:
            logger.info("使用缓存数据")
            return cached_data
    
    # 使用稳定数据源
    try:
        data = fetch_limit_up_stable(source='auto', trade_date=trade_date)
        
        # 保存到缓存
        if data and use_cache:
            cache.save(
                trade_date or datetime.now().strftime('%Y-%m-%d'),
                data
            )
        
        return data
        
    except Exception as e:
        logger.error(f"数据获取失败: {e}")
        raise
```

### 方法2: 直接调用

在任何需要的地方：

```python
from data.adapters.stable_sources import fetch_limit_up_stable

# 获取今日涨停
data = fetch_limit_up_stable()

# 获取指定日期
data = fetch_limit_up_stable(trade_date='2026-06-15')

print(f"获取到 {len(data)} 条涨停记录")
```

---

## 💡 备选方案

### 如果不想申请Token，使用mootdx

#### 安装mootdx

```bash
pip install mootdx
```

#### 测试

```bash
python scripts/test_stable_sources.py
```

mootdx会自动连接通达信服务器，无需任何配置。

**优势**：
- ✅ 完全免费
- ✅ 无需注册
- ✅ 不封IP

**劣势**：
- ⚠️ 不提供涨停原因
- ⚠️ 需要自己判断涨停条件

---

## 🔍 验证是否正常工作

### 运行完整测试

```bash
python scripts/test_stable_sources.py
```

### 查看实际数据

```python
from data.adapters.stable_sources import fetch_limit_up_stable

data = fetch_limit_up_stable()

if data:
    print(f"✓ 成功获取 {len(data)} 条涨停记录")
    
    # 查看详细信息
    for stock in data[:5]:
        print(f"\n{stock['stock_code']} {stock['stock_name']}")
        print(f"  价格: {stock['current_price']}")
        print(f"  涨跌幅: {stock['change_pct']}%")
        print(f"  换手率: {stock['turnover_rate']}%")
        print(f"  连续涨停: {stock['continuous_limit_up']}天")
        if stock.get('reason'):
            print(f"  原因: {stock['reason']}")
else:
    print("✗ 未获取到数据（可能非交易日）")
```

---

## ❓ 常见问题

### Q1: Token在哪里查看？

访问 http://www.fxyz.site/apply，登录后在"个人中心"查看。

### Q2: 免费版的限制是什么？

- 每日调用次数：约100次
- 数据延迟：实时
- 功能：完整

对于个人量化交易完全够用。

### Q3: mootdx安装失败怎么办？

```bash
# 尝试升级pip
python -m pip install --upgrade pip

# 重新安装
pip install mootdx
```

### Q4: 如何知道今天是否有涨停股票？

访问任意财经网站查看：
- 东方财富: https://quote.eastmoney.com/ztb/
- 同花顺: https://www.10jqka.com.cn/

如果确实有涨停但API返回空，检查Token配置或网络连接。

### Q5: 能否同时使用多个数据源？

可以！系统会自动故障转移：

```python
# 自动选择，失败时切换下一个
data = fetch_limit_up_stable(source='auto')
```

---

## 📚 下一步

1. **查看详细文档**: [docs/STABLE_DATA_SOURCES.md](file://E:/ProgramData/ai_quant_trading/docs/STABLE_DATA_SOURCES.md)
2. **了解多数据源架构**: [docs/MULTI_SOURCE_DATA_FETCH.md](file://E:/ProgramData/ai_quant_trading/docs/MULTI_SOURCE_DATA_FETCH.md)
3. **开始策略开发**: 数据获取正常后，可以继续实现二板打法策略

---

## 🎉 完成！

现在您已经：
- ✅ 选择了稳定的数据源
- ✅ 完成了配置
- ✅ 通过了测试
- ✅ 集成到项目中

接下来可以专注于策略开发了！
