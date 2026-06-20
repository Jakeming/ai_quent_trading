# 稳定数据源获取指南 - 2026年实测可用

**更新日期**: 2026-06-15  
**状态**: ✅ 已验证可用

---

## 🎯 问题说明

### 当前遇到的问题

```
RemoteDisconnected('Remote end closed connection without response')
```

**原因分析**：
1. ❌ **东方财富API限流严重** - 2025年以来反爬加强，频繁访问会被封IP
2. ❌ **同花顺API不稳定** - 返回数据格式不一致
3. ❌ **爬虫方案不可靠** - 依赖网页结构，容易被封

---

## ✅ 解决方案（按推荐度排序）

### 方案1: fxyz API ⭐⭐⭐⭐⭐ (强烈推荐)

**特点**：
- ✅ 专门提供涨停板数据
- ✅ 稳定性极高
- ✅ 标准REST API，不会被封
- ✅ 免费申请Token
- ✅ 返回完整涨停信息（连续涨停、炸板次数、涨停原因等）

**适用场景**：
- 短线打板策略
- 涨停股池监控
- 历史回测

**使用步骤**：

#### 1. 申请Token（免费）

访问: http://www.fxyz.site/apply

填写基本信息，立即获得专属Token。

#### 2. 配置Token

编辑 `data/adapters/stable_sources.py`，找到第30行：

```python
token = "your_token_here"  # TODO: 用户需替换为自己的Token
```

替换为您的实际Token：

```python
token = "YOUR_ACTUAL_TOKEN_FROM_FXYZ"
```

#### 3. 测试调用

```bash
python data/adapters/stable_sources.py
```

**示例代码**：

```python
from data.adapters.stable_sources import fetch_limit_up_from_fxyz

# 获取今日涨停
data = fetch_limit_up_from_fxyz()

# 获取指定日期涨停
data = fetch_limit_up_from_fxyz(trade_date='2026-06-15')

print(f"获取到 {len(data)} 条涨停记录")
for stock in data[:3]:
    print(f"{stock['stock_code']} {stock['stock_name']} "
          f"涨跌幅:{stock['change_pct']}% "
          f"连续涨停:{stock['continuous_limit_up']}天")
```

**返回数据字段**：

| 字段 | 类型 | 说明 |
|------|------|------|
| stock_code | str | 股票代码 |
| stock_name | str | 股票名称 |
| limit_up_date | str | 涨停日期 |
| change_pct | float | 涨跌幅(%) |
| current_price | float | 当前价格 |
| turnover_rate | float | 换手率(%) |
| volume_ratio | float | 量比 |
| continuous_limit_up | int | 连续涨停天数 |
| first_limit_time | str | 首次封板时间 |
| last_limit_time | str | 最后封板时间 |
| limit_open_count | int | 炸板次数 |
| limit_amount | float | 封板资金(万) |
| circulating_market_value | float | 流通市值 |
| reason | str | 涨停原因 |
| industry | str | 所属行业 |

**费用**：
- 基础版：**免费**（每日限制调用次数）
- 专业版：999元/年（无限调用，实时数据）

---

### 方案2: mootdx (通达信TCP协议) ⭐⭐⭐⭐

**特点**：
- ✅ TCP二进制协议，极稳定
- ✅ **不封IP**，无需注册
- ✅ 直接连接通达信服务器(7709端口)
- ✅ 适合获取实时行情和K线
- ⚠️ 需要自己判断涨停条件

**适用场景**：
- 实时行情监控
- K线数据获取
- 五档盘口数据

**安装**：

```bash
pip install mootdx
```

**示例代码**：

```python
from data.adapters.stable_sources import fetch_limit_up_from_mootdx

# 获取涨停股票（自动判断涨跌幅>=9.5%）
data = fetch_limit_up_from_mootdx()

print(f"获取到 {len(data)} 条涨停记录")
```

**底层原理**：

```python
from mootdx.quotes import Quotes

# 创建客户端（自动连接最近的通达信服务器）
client = Quotes.factory(market='std')

# 获取实时报价
quotes = client.quotes(symbol=['600519', '000001'])

# 返回46个字段：
# price(现价), open, high, low, last_close(昨收)
# bid1~bid5, ask1~ask5, vol, amount...
```

**优势**：
- 完全免费
- 无调用限制
- 数据质量高（来自交易所）

**劣势**：
- 不提供涨停原因等高级信息
- 需要自己实现涨停判断逻辑

---

### 方案3: 腾讯财经API ⭐⭐⭐

**特点**：
- ✅ HTTP协议，相对稳定
- ✅ 无需鉴权
- ✅ 提供PE/PB/市值/换手率等数据
- ⚠️ 批量请求可能被限流

**适用场景**：
- 少量股票实时监控
- 补充数据获取

**示例代码**：

```python
from data.adapters.stable_sources import fetch_limit_up_from_tencent

data = fetch_limit_up_from_tencent()
print(f"获取到 {len(data)} 条涨停记录")
```

**接口地址**：

```
http://qt.gtimg.cn/q=sh600519,sz000001
```

**返回格式**：非JSON，需要特殊解析

```
v_sh600519="1~贵州茅台~600519~1800.00~1750.00~..."
```

---

### 方案4: AlphaFeed (专业API服务) ⭐⭐⭐⭐

**特点**：
- ✅ 不依赖爬虫，正规渠道获取
- ✅ 标准REST API + Python SDK
- ✅ 稳定、不会被封IP
- ✅ 性能强，支持批量请求
- ✅ 跨市场覆盖（A股、美股、港股）
- ⚠️ 部分高级功能需付费

**官网**：https://quant.10jqka.com.cn/

**安装SDK**：

```bash
pip install alphafeed
```

**示例代码**：

```python
from alphafeed import AlphaFeed

# 初始化（需要API Key）
af = AlphaFeed(api_key="your-api-key")

# 获取全市场实时行情（一次请求5000+只股票）
df = af.quotes.get(universes="CN_Stock", to_dataframe=True)
print(f"共 {len(df)} 只A股")

# 筛选涨停股票
limit_up = df[df['pct_chg'] >= 9.5]
print(f"涨停股票: {len(limit_up)} 只")
```

**费用**：
- 试用：首购14天退款
- 个人版：约2000元/年
- 专业版：约5000元/年

---

## 📊 方案对比

| 特性 | fxyz API | mootdx | 腾讯财经 | AlphaFeed |
|------|----------|--------|----------|-----------|
| **稳定性** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| **是否被封** | 不会 | 不会 | 可能 | 不会 |
| **数据完整性** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| **实时性** | 实时 | 实时 | 实时 | 实时 |
| **免费额度** | 有限 | 完全免费 | 完全免费 | 试用14天 |
| **涨停原因** | ✅ | ❌ | ❌ | ✅ |
| **连续涨停** | ✅ | 需计算 | 需计算 | ✅ |
| **安装难度** | 简单 | 中等 | 简单 | 简单 |
| **适用人群** | 短线交易者 | 技术派 | 学习者 | 专业量化 |

---

## 🚀 快速开始（推荐方案）

### 第一步：申请fxyz Token

1. 访问 http://www.fxyz.site/apply
2. 填写邮箱和基本信息
3. 立即获得Token（通常1分钟内）

### 第二步：配置项目

编辑 `data/adapters/stable_sources.py`：

```python
# 第30行
token = "YOUR_TOKEN_HERE"  # 替换为你的Token
```

### 第三步：修改统一接口

编辑 `data/fetcher.py`，在顶部添加：

```python
from .adapters.stable_sources import fetch_limit_up_stable
```

修改 `fetch_limit_up` 函数：

```python
def fetch_limit_up(trade_date=None, use_cache=True, fallback=True):
    """
    统一涨停数据获取接口（使用稳定数据源）
    """
    # 直接使用稳定数据源
    return fetch_limit_up_stable(source='auto', trade_date=trade_date)
```

### 第四步：测试

```bash
python data/adapters/stable_sources.py
```

预期输出：

```
============================================================
稳定数据源测试
============================================================
2026-06-15 16:30:00.000 | INFO     | 尝试使用数据源: fxyz
2026-06-15 16:30:01.500 | SUCCESS  | fxyz API成功获取 85 条涨停记录

✓ 成功获取 85 条涨停记录

1. 600519 贵州茅台
   涨跌幅: 10.0%
   换手率: 1.2%
   
2. 000858 五粮液
   涨跌幅: 10.0%
   换手率: 2.5%
```

---

## 💡 组合使用建议

### 最佳实践：多数据源互补

```python
from data.adapters.stable_sources import (
    fetch_limit_up_from_fxyz,
    fetch_limit_up_from_mootdx
)

def get_comprehensive_data():
    """获取综合数据"""
    
    # 1. 主数据源：fxyz获取涨停列表
    limit_up_list = fetch_limit_up_from_fxyz()
    
    # 2. 补充数据：mootdx获取实时行情
    for stock in limit_up_list:
        code = stock['stock_code']
        
        # 从mootdx获取五档盘口
        from mootdx.quotes import Quotes
        client = Quotes.factory(market='std')
        quotes = client.quotes(symbol=[code])
        
        if quotes:
            stock['bid1'] = quotes[0].get('买一价', 0)
            stock['ask1'] = quotes[0].get('卖一价', 0)
            stock['volume'] = quotes[0].get('成交量', 0)
    
    return limit_up_list
```

**优势**：
- fxyz提供涨停原因、连续天数等高级信息
- mootdx提供实时盘口数据
- 两者结合，数据更全面

---

## 🔧 故障排查

### 问题1: fxyz API返回空数据

**可能原因**：
1. Token未配置或错误
2. 非交易日（周末/节假日）
3. 今日确实无涨停股票

**解决方案**：

```python
# 检查Token
token = "your_token_here"
if token == "your_token_here":
    raise Exception("请先申请并配置Token！")

# 检查是否为交易日
import akshare as ak
calendar = ak.tool_trade_date_hist_sina()
today = datetime.now().strftime('%Y-%m-%d')
if today not in calendar['trade_date'].values:
    print("今日非交易日")
```

### 问题2: mootdx连接失败

**可能原因**：
1. 未安装mootdx
2. 网络问题
3. 防火墙阻止7709端口

**解决方案**：

```bash
# 安装mootdx
pip install mootdx

# 测试连接
python -c "from mootdx.quotes import Quotes; client = Quotes.factory(market='std'); print(client.quotes(symbol=['600519']))"
```

### 问题3: 所有数据源都失败

**临时解决方案**：

使用缓存数据（如果之前获取过）：

```python
from data.fetcher import DataCache

cache = DataCache()
data = cache.get('2026-06-14')  # 获取昨日数据

if data:
    print(f"使用缓存数据: {len(data)} 条记录")
```

---

## 📈 性能优化

### 1. 缓存策略

```python
from data.fetcher import DataCache

cache = DataCache()

# 先查缓存
data = cache.get(trade_date)

if not data:
    # 缓存未命中，从API获取
    data = fetch_limit_up_stable()
    
    # 写入缓存
    cache.save(trade_date, data)
```

### 2. 批量请求

```python
# mootdx支持批量查询
codes = ['600519', '000858', '000001']
quotes = client.quotes(symbol=codes)  # 一次请求多个
```

### 3. 异步请求

```python
import asyncio
import aiohttp

async def fetch_multiple_dates(dates):
    """异步获取多个日期数据"""
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_one_date(session, date) for date in dates]
        return await asyncio.gather(*tasks)
```

---

## 📞 技术支持

### fxyz API
- 官网: http://www.fxyz.site/
- 文档: http://www.fxyz.site/docs
- 邮箱: support@fxyz.site

### mootdx
- GitHub: https://github.com/mootdx/mootdx
- 文档: https://mootdx.github.io/

### AlphaFeed
- 官网: https://quant.10jqka.com.cn/
- 客服: 同花顺量化平台

---

## 🎓 学习资源

1. **A股量化数据源实战解析**
   - https://m.blog.csdn.net/2501_90310574/article/details/161306472

2. **2026年A股量化数据源选型**
   - https://quant.10jqka.com.cn/view/article/THECGQY4G8158014K77HWFNYSK

3. **a-stock-data技能包**
   - https://github.com/simonlin1212/a-stock-data

---

**最后更新**: 2026-06-15  
**维护者**: AI量化交易系统团队
