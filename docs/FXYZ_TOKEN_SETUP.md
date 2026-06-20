# fxyz API Token 配置指南

**目标**: 获取稳定的A股涨停数据

---

## 📝 步骤1: 申请Token（2分钟）

### 访问官网

打开浏览器，访问: **http://www.fxyz.site/apply**

### 填写信息

通常需要填写：
- 邮箱地址
- 用户名（可选）
- 使用场景（选择"个人量化交易"或"学习研究"）

### 获取Token

提交后，系统会立即显示您的专属Token，类似：
```
abc123def456ghi789jkl012mno345pq
```

**重要**: 请复制并保存这个Token！

---

## 🔧 步骤2: 配置Token到项目

### 方法1: 直接修改代码（推荐新手）

1. 打开文件: `data/adapters/stable_sources.py`

2. 找到第30行左右：
   ```python
   token = "your_token_here"  # TODO: 用户需替换为自己的Token
   ```

3. 替换为您的实际Token：
   ```python
   token = "abc123def456ghi789jkl012mno345pq"  # 您的Token
   ```

4. 保存文件

### 方法2: 使用环境变量（推荐生产环境）

1. 打开 `.env` 文件

2. 添加一行：
   ```ini
   FXYZ_API_TOKEN=abc123def456ghi789jkl012mno345pq
   ```

3. 修改 `stable_sources.py` 读取环境变量：
   ```python
   import os
   token = os.getenv('FXYZ_API_TOKEN', 'your_token_here')
   ```

---

## ✅ 步骤3: 测试配置

运行测试脚本：

```bash
python scripts/test_stable_sources.py
```

**预期输出**：

```
============================================================
测试1: fxyz API
============================================================
2026-06-15 17:40:00.000 | INFO     | 开始从fxyz API获取2026-06-15涨停数据...
2026-06-15 17:40:01.500 | SUCCESS  | fxyz API成功获取 85 条涨停记录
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

## 🎯 步骤4: 查看今日涨停榜

```bash
python scripts/get_today_limit_up.py
```

**预期输出**：

```
================================================================================
📊 今日沪深A股涨停榜 - 2026-06-15
================================================================================

✅ 共获取 85 只涨停股票

序号     代码         名称           涨跌幅        换手率        连板       封板资金(万)
--------------------------------------------------------------------------------
1      600519     贵州茅台          10.00%     1.20%    2天✨          50,000
2      000858     五粮液            10.00%     2.50%    1天            30,000
...

================================================================================
📈 统计分析
================================================================================

连板分布:
  5连板:  2只 ████████████████████
  3连板:  5只 ████████████████████████████████████████████████
  2连板: 10只 ████████████████████████████████████████████████████████████████████
  1连板: 68只 ████████████████████████████████████████████████████████████████████████████████

平均换手率: 3.45%
最高连板: 5连板 (2只)
  - 600XXX XXXX
  - 000XXX XXXX

热门涨停原因:
  - 新能源: 15只
  - 人工智能: 12只
  - 芯片半导体: 10只
  - 医药生物: 8只
  - 消费: 6只

================================================================================
```

---

## ❓ 常见问题

### Q1: Token在哪里查看？

访问 http://www.fxyz.site/apply，登录后在"个人中心"或"API管理"中查看。

### Q2: Token有有效期吗？

- 免费版Token：通常永久有效
- 专业版Token：按订阅期限

### Q3: 免费版的限制是什么？

- 每日调用次数：约100次
- 数据延迟：实时（与付费版相同）
- 功能：完整（包含涨停原因、连续天数等）

对于个人量化交易完全够用。

### Q4: Token泄露了怎么办？

1. 立即访问官网重新生成Token
2. 更新项目中的配置
3. 不要将Token上传到公开代码仓库

### Q5: 提示"Token无效"怎么办？

1. 检查是否复制完整（不要有多余空格）
2. 确认Token未过期
3. 联系fxyz客服：support@fxyz.site

---

## 💡 高级用法

### 获取历史涨停数据

```python
from data.adapters.stable_sources import fetch_limit_up_from_fxyz

# 获取指定日期的涨停数据
data = fetch_limit_up_from_fxyz(trade_date='2026-06-14')

print(f"2026-06-14 涨停股票: {len(data)} 只")
```

### 批量获取多日数据

```python
from datetime import datetime, timedelta

dates = []
for i in range(30):  # 最近30天
    date = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
    dates.append(date)

all_data = {}
for date in dates:
    try:
        data = fetch_limit_up_from_fxyz(trade_date=date)
        all_data[date] = data
        print(f"{date}: {len(data)} 只涨停")
    except Exception as e:
        print(f"{date}: 失败 - {e}")
```

### 保存到数据库

```python
from data_storage.init_db import StockLimitUp
from sqlalchemy.orm import Session

# 假设已有session
def save_to_db(data, session: Session):
    for stock in data:
        record = StockLimitUp(
            stock_code=stock['stock_code'],
            stock_name=stock['stock_name'],
            limit_up_date=stock['limit_up_date'],
            change_pct=stock['change_pct'],
            # ... 其他字段
        )
        session.add(record)
    session.commit()
```

---

## 📞 技术支持

- 官网: http://www.fxyz.site/
- 文档: http://www.fxyz.site/docs
- 邮箱: support@fxyz.site
- QQ群: （如果有）

---

## 🎉 完成！

现在您已经：
- ✅ 申请了fxyz Token
- ✅ 配置到项目中
- ✅ 通过了测试
- ✅ 可以获取完整的涨停数据

接下来可以：
1. 开发二板打法策略
2. 实现涨停股监控
3. 进行历史回测

祝您投资顺利！📈
