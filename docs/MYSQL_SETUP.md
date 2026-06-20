# MySQL 数据库配置指南

**日期**: 2026-06-15  
**版本**: v1.0

---

## 📋 目录

1. [问题说明](#问题说明)
2. [解决方案1: 使用SQLite（推荐）](#解决方案1-使用sqlite推荐)
3. [解决方案2: 启动MySQL服务](#解决方案2-启动mysql服务)
4. [解决方案3: 安装MySQL](#解决方案3-安装mysql)
5. [对比说明](#对比说明)

---

## 🔍 问题说明

您遇到的错误：
```
DBMS: MySQL (no ver.)
Connection refused: connect.
```

**原因分析**：
1. MySQL服务未启动
2. MySQL服务不存在（未安装）
3. 权限不足无法启动服务
4. 端口被占用或配置错误

---

## ✅ 解决方案1: 使用SQLite（推荐）

### 为什么选择SQLite？

✅ **无需安装** - Python内置支持  
✅ **零配置** - 不需要启动服务  
✅ **开发友好** - 单文件数据库，便于测试  
✅ **功能完整** - 支持所有SQLAlchemy特性  
✅ **性能足够** - 对于开发和中小规模应用完全够用  

### 配置步骤

#### 1. 检查当前配置

打开 `.env` 文件，确认已配置：

```ini
# SQLite 连接字符串（用于快速测试，无需安装MySQL）
DATABASE_URL=sqlite:///E:/ProgramData/ai_quant_trading/data_storage/ai_quant_trading.db
```

#### 2. 注释掉MySQL配置

确保MySQL配置行被注释：

```ini
# MySQL 连接字符串（需要启动MySQL服务）
# DATABASE_URL=mysql+pymysql://root:123456@localhost:3306/ai_quant_trading
```

#### 3. 初始化数据库

```bash
python scripts/init_database.py
```

预期输出：
```
============================================================
AI量化交易系统 - 数据库初始化
============================================================
尝试连接数据库: sqlite:///E:/ProgramData/ai_quant_trading/data_storage/ai_quant_trading.db
✓ 数据库连接成功
✓ 表创建完成
✓ 验证通过：找到 5 个表
```

#### 4. 运行测试

```bash
python scripts/test_database.py
```

### 注意事项

⚠️ **SQLite的限制**：
- 不支持并发写入（但本项目是单进程写入）
- 不适合大规模生产环境（>10万用户）
- 缺少某些高级功能（分区、复制等）

✅ **对于本项目**：
- 个人量化交易 → SQLite完全够用
- 数据量 < 100万条 → 性能无差异
- 单用户访问 → 无并发问题

---

## 🔧 解决方案2: 启动MySQL服务

如果您已经安装了MySQL，只是服务未启动：

### 方法1: 使用PowerShell（管理员权限）

1. **以管理员身份运行PowerShell**
   - 右键点击PowerShell图标
   - 选择"以管理员身份运行"

2. **启动MySQL服务**

```powershell
Start-Service -Name MySQL
```

3. **检查服务状态**

```powershell
Get-Service -Name MySQL* | Select-Object Name, Status, DisplayName
```

预期输出：
```
Name   Status DisplayName
----   ------ -----------
MySQL Running MySQL
```

### 方法2: 使用Windows服务管理器

1. 按 `Win + R` 打开运行对话框
2. 输入 `services.msc` 并回车
3. 找到 "MySQL" 服务
4. 右键点击 → 选择"启动"
5. （可选）设置为"自动启动"

### 方法3: 使用命令行（管理员）

```cmd
net start MySQL
```

### 配置.env文件

启动成功后，修改 `.env`：

```ini
# 取消注释并配置MySQL连接
DATABASE_URL=mysql+pymysql://root:YOUR_PASSWORD@localhost:3306/ai_quant_trading

# 注释掉SQLite配置
# DATABASE_URL=sqlite:///E:/ProgramData/ai_quant_trading/data_storage/ai_quant_trading.db
```

替换 `YOUR_PASSWORD` 为您的MySQL root密码。

### 初始化MySQL数据库

```bash
python scripts/init_database.py
```

---

## 💾 解决方案3: 安装MySQL

如果尚未安装MySQL：

### 选项1: 安装MySQL Community Server（免费）

1. **下载安装包**
   - 访问: https://dev.mysql.com/downloads/mysql/
   - 选择 Windows (x86, 64-bit), MSI Installer

2. **安装步骤**
   - 运行安装程序
   - 选择 "Developer Default" 或 "Server only"
   - 设置root密码（务必记住！）
   - 配置端口（默认3306）
   - 设置服务名称（默认MySQL）
   - 完成安装

3. **验证安装**

```bash
mysql --version
```

### 选项2: 使用XAMPP/WAMP（包含MySQL）

适合初学者，一键安装Apache + MySQL + PHP

- XAMPP: https://www.apachefriends.org/
- WAMP: https://www.wampserver.com/

### 选项3: 使用Docker（推荐开发者）

```bash
# 拉取MySQL镜像
docker pull mysql:8.0

# 运行容器
docker run --name mysql-container ^
    -e MYSQL_ROOT_PASSWORD=123456 ^
    -p 3306:3306 ^
    -d mysql:8.0

# 检查运行状态
docker ps
```

配置 `.env`:
```ini
DATABASE_URL=mysql+pymysql://root:123456@localhost:3306/ai_quant_trading
```

---

## 📊 对比说明

| 特性 | SQLite | MySQL |
|------|--------|-------|
| **安装难度** | ⭐ 无需安装 | ⭐⭐⭐ 需要安装配置 |
| **启动服务** | ⭐ 自动 | ⭐⭐ 需要手动启动 |
| **性能（小数据）** | ⭐⭐⭐ 快 | ⭐⭐ 中等 |
| **性能（大数据）** | ⭐⭐ 中等 | ⭐⭐⭐ 优秀 |
| **并发支持** | ⭐ 弱 | ⭐⭐⭐ 强 |
| **网络访问** | ❌ 不支持 | ✅ 支持 |
| **备份恢复** | ⭐⭐⭐ 复制文件 | ⭐⭐ 需要工具 |
| **适用场景** | 开发/测试/小型应用 | 生产/大型应用 |

---

## 🎯 推荐方案

### 对于本项目的建议：

**阶段1: 开发和测试（当前）**
- ✅ 使用 **SQLite**
- 理由：快速上手，零配置，专注于策略开发

**阶段2: 实盘前准备**
- 🔄 迁移到 **MySQL**
- 理由：生产环境稳定性，多用户支持

**阶段3: 生产环境**
- 🚀 考虑 **MySQL集群** 或 **PostgreSQL**
- 理由：高可用，容灾备份

---

## 🔄 在SQLite和MySQL之间切换

### 从SQLite切换到MySQL

1. **停止程序**
2. **修改.env**
   ```ini
   # 注释SQLite
   # DATABASE_URL=sqlite:///...
   
   # 启用MySQL
   DATABASE_URL=mysql+pymysql://root:password@localhost:3306/ai_quant_trading
   ```
3. **初始化MySQL**
   ```bash
   python scripts/init_database.py
   ```
4. **（可选）迁移数据**
   - 使用SQLite导出工具
   - 导入到MySQL

### 从MySQL切换到SQLite

1. **停止程序**
2. **修改.env**
   ```ini
   DATABASE_URL=sqlite:///E:/ProgramData/ai_quant_trading/data_storage/ai_quant_trading.db
   # DATABASE_URL=mysql+pymysql://...
   ```
3. **重新初始化**
   ```bash
   python scripts/init_database.py
   ```

---

## ❓ 常见问题

### Q1: 如何知道当前使用的是哪个数据库？

```python
import os
from dotenv import load_dotenv

load_dotenv()
db_url = os.getenv('DATABASE_URL')
print(f"当前数据库: {db_url}")

if db_url.startswith('sqlite'):
    print("使用SQLite")
elif db_url.startswith('mysql'):
    print("使用MySQL")
```

### Q2: SQLite数据库文件在哪里？

```
E:\ProgramData\ai_quant_trading\data_storage\ai_quant_trading.db
```

可以直接复制此文件进行备份。

### Q3: MySQL忘记密码怎么办？

**重置MySQL root密码**：

1. 停止MySQL服务
2. 以安全模式启动：
   ```bash
   mysqld --skip-grant-tables
   ```
3. 无密码登录：
   ```bash
   mysql -u root
   ```
4. 重置密码：
   ```sql
   ALTER USER 'root'@'localhost' IDENTIFIED BY 'new_password';
   FLUSH PRIVILEGES;
   ```
5. 重启MySQL服务

### Q4: 端口3306被占用怎么办？

**查找占用端口的进程**：

```powershell
netstat -ano | findstr :3306
```

**解决方案**：
1. 停止占用端口的进程
2. 或修改MySQL配置文件 `my.ini`，更改端口
3. 更新 `.env` 中的端口号

---

## 📞 需要帮助？

如果遇到其他问题：

1. 查看日志文件：`logs/system/`
2. 检查Python依赖：`pip list | findstr pymysql`
3. 测试数据库连接：`python scripts/test_database.py`

---

**最后更新**: 2026-06-15
