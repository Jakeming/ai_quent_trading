"""
同花顺数据文件深度分析（第二版）
专门分析第一轮扫描发现的 3 个 SQLite 数据库和券商交易数据文件
"""
import os
import sqlite3
import sys

THS_PATH = r"D:\同花顺软件\同花顺"
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "..", "logs", "ths_data_analysis.txt")


def log(msg):
    print(msg)
    with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def analyze_sqlite(rel_path, full_path):
    """分析 SQLite 数据库"""
    log(f"\n{'='*70}")
    log(f"  SQLite 数据库: {rel_path}")
    log(f"  大小: {os.path.getsize(full_path)} bytes")
    log(f"{'='*70}")

    try:
        conn = sqlite3.connect(full_path)
        cursor = conn.cursor()

        # 获取所有表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()

        if not tables:
            log("  (无表)")
            conn.close()
            return

        for (table_name,) in tables:
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = cursor.fetchall()
            col_info = "\n    ".join(
                [f"{col[1]} ({col[2]}){' PK' if col[5] else ''}" for col in columns]
            )

            # 行数
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                row_count = cursor.fetchone()[0]
            except:
                row_count = -1

            log(f"\n  📋 表: {table_name} ({row_count} 行)")
            log(f"    列:\n    {col_info}")

            # 显示前 3 行数据
            if row_count > 0:
                try:
                    cursor.execute(f"SELECT * FROM {table_name} LIMIT 3")
                    rows = cursor.fetchall()
                    log(f"    前 {min(3, row_count)} 行数据:")
                    for row in rows:
                        # 截断长文本
                        truncated = []
                        for v in row:
                            s = str(v)
                            if len(s) > 60:
                                s = s[:60] + "..."
                            truncated.append(s)
                        log(f"      {truncated}")
                except Exception as e:
                    log(f"     (读取数据失败: {e})")

        conn.close()

    except Exception as e:
        log(f"  打开失败: {e}")


def analyze_text_file(rel_path, full_path):
    """分析文本文件的前 20 行"""
    size = os.path.getsize(full_path)
    if size > 100 * 1024:  # 100KB以上跳过
        return

    log(f"\n  📄 {rel_path} ({size} bytes)")
    try:
        with open(full_path, "r", encoding="gbk", errors="ignore") as f:
            content = f.read(2000)
        log(f"    前 2000 字符:\n{content[:500]}")
    except Exception as e:
        log(f"    读取失败: {e}")


def main():
    log("=" * 70)
    log("  同花顺数据文件深度分析")
    log("=" * 70)

    # 1. 分析 3 个 SQLite 数据库
    dbs = [
        (r"RES\Zyy\auser.dat", "用户数据"),
        (r"RES\Zyy\history\hisinfo.dat", "历史数据"),
        (r"offapp\db\native_engine.db", "引擎数据"),
    ]

    for rel_path, desc in dbs:
        full = os.path.join(THS_PATH, rel_path)
        if os.path.exists(full):
            log(f"\n>>> 发现 {desc}: {rel_path}")
            analyze_sqlite(rel_path, full)
        else:
            log(f"\n>>> {desc} 不存在: {rel_path}")

    # 2. 分析平安证券交易数据
    log(f"\n{'='*70}")
    log(f"  平安证券交易数据文件")
    log(f"{'='*70}")

    pingan_dir = os.path.join(THS_PATH, "mx_508621458", "平安证券")
    if os.path.exists(pingan_dir):
        for fname in os.listdir(pingan_dir):
            fpath = os.path.join(pingan_dir, fname)
            if os.path.isfile(fpath):
                analyze_text_file(f"mx_508621458\\平安证券\\{fname}", fpath)
    else:
        log("  (平安证券目录不存在)")

    # 3. 分析模拟炒股数据
    log(f"\n{'='*70}")
    log(f"  模拟炒股数据文件")
    log(f"{'='*70}")

    mn_dir = os.path.join(THS_PATH, "mx_508621458", "模拟炒股")
    if os.path.exists(mn_dir):
        for fname in os.listdir(mn_dir):
            fpath = os.path.join(mn_dir, fname)
            if os.path.isfile(fpath):
                analyze_text_file(f"mx_508621458\\模拟炒股\\{fname}", fpath)
    else:
        log("  (模拟炒股目录不存在)")

    # 4. 查看性能日志（最近交易日）
    log(f"\n{'='*70}")
    log(f"  最近交易日日志")
    log(f"{'='*70}")

    perf_dir = os.path.join(THS_PATH, "performance", "Log")
    if os.path.exists(perf_dir):
        logs = sorted([f for f in os.listdir(perf_dir) if f.endswith(".log")], reverse=True)
        for log_file in logs[:3]:
            fpath = os.path.join(perf_dir, log_file)
            analyze_text_file(f"performance\\Log\\{log_file}", fpath)

    log(f"\n{'='*70}")
    log(f"  分析完成！结果已保存至: {OUTPUT_FILE}")
    log(f"{'='*70}")


if __name__ == "__main__":
    main()
