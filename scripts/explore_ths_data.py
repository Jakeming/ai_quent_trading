"""
同花顺本地数据文件探索脚本
运行此脚本扫描同花顺安装目录，发现持仓、委托、成交等数据文件

使用方法：
1. 确保同花顺已安装且至少登录过一次交易账号
2. 运行: python scripts/explore_ths_data.py
"""

import os
import sqlite3
import struct
from pathlib import Path
from datetime import datetime

# ============ 配置 ============
# 同花顺安装路径（修改为你实际的路径）
THS_PATHS = [
    r"D:\同花顺软件\同花顺",
    r"C:\同花顺",
    r"C:\THS",
    r"D:\THS",
    r"C:\Program Files\THS",
]

# 用户数据目录常见子路径
USER_DATA_PATTERNS = [
    "USERDATA",
    "data",
    "Data",
    "config",
    "Cache",
    "T0002",
    "transaction",
    "Trade",
    "trade",
    "stock",
]

# 关心的文件扩展名
INTERESTING_EXTENSIONS = {'.db', '.dat', '.bin', '.json', '.csv', '.xml', '.log', '.ini'}

# 文件大小限制（只分析 1MB 以内的文件）
MAX_FILE_SIZE = 1 * 1024 * 1024


def scan_directory(root_path):
    """递归扫描目录，查找可能包含交易数据的文件"""
    root = Path(root_path)
    if not root.exists():
        print(f"  [跳过] 目录不存在: {root}")
        return []

    results = []

    for dirpath, dirnames, filenames in os.walk(str(root)):
        # 跳过太大的子目录
        try:
            dir_size = sum(
                os.path.getsize(os.path.join(dirpath, f))
                for f in filenames
                if os.path.isfile(os.path.join(dirpath, f))
            )
            if dir_size > 100 * 1024 * 1024:  # 超过100MB跳过
                continue
        except:
            continue

        for filename in filenames:
            filepath = os.path.join(dirpath, filename)
            ext = os.path.splitext(filename)[1].lower()

            if ext not in INTERESTING_EXTENSIONS:
                continue

            try:
                file_size = os.path.getsize(filepath)
                if file_size > MAX_FILE_SIZE:
                    continue

                mtime = os.path.getmtime(filepath)
                modified = datetime.fromtimestamp(mtime).strftime('%Y-%m-%d %H:%M')

                results.append({
                    'path': filepath,
                    'rel_path': os.path.relpath(filepath, str(root)),
                    'size': file_size,
                    'ext': ext,
                    'modified': modified,
                    'dir_name': os.path.basename(dirpath),
                })
            except:
                continue

    return results


def try_open_sqlite(filepath):
    """尝试作为 SQLite 数据库打开"""
    try:
        conn = sqlite3.connect(filepath)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        if tables:
            table_info = []
            for (table_name,) in tables:
                cursor.execute(f"PRAGMA table_info({table_name})")
                columns = cursor.fetchall()
                col_names = [col[1] for col in columns]
                # 查看行数
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                    row_count = cursor.fetchone()[0]
                except:
                    row_count = -1
                table_info.append({
                    'name': table_name,
                    'columns': col_names,
                    'rows': row_count,
                })
            conn.close()
            return table_info
        conn.close()
        return None
    except:
        return None


def check_keywords_in_file(filepath, keywords):
    """在文件中搜索关键词（仅限文本文件）"""
    try:
        with open(filepath, 'r', encoding='gbk', errors='ignore') as f:
            content = f.read(50000)  # 只读前50k字符
            found = [kw for kw in keywords if kw in content]
            return found if found else None
    except:
        return None


def analyze_file(filepath):
    """分析单个文件"""
    result = {
        'path': filepath,
        'is_sqlite': False,
        'tables': None,
        'keywords': None,
        'note': ''
    }

    ext = os.path.splitext(filepath)[1].lower()

    # 尝试 SQLite
    tables = try_open_sqlite(filepath)
    if tables:
        result['is_sqlite'] = True
        result['tables'] = tables
        return result

    # 对于小文件，搜索关键词
    file_size = os.path.getsize(filepath)
    if file_size < 200 * 1024:  # 只分析200KB以下的小文件
        kw_found = check_keywords_in_file(filepath, [
            '持仓', '委托', '成交', '资金', '股票', '股份',
            'position', 'order', 'trade', 'holding',
            'buy', 'sell', 'stock', 'account',
            'user', 'config', 'login',
        ])
        if kw_found:
            result['keywords'] = kw_found
            return result

    # 对于二进制小文件，尝试解析表头
    if file_size < 50 * 1024 and file_size > 20:
        try:
            with open(filepath, 'rb') as f:
                header = f.read(64)
            # 检查是否有可读文本在头中
            readable = ''.join(chr(b) for b in header if 32 <= b < 127)
            if len(readable) > 4:
                result['note'] = f"Binary header: {readable[:60]}"
        except:
            pass

    return result


def print_separator(title):
    """打印带标题的分隔线"""
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")


def print_table_info(table_info):
    """格式化打印表信息"""
    for t in table_info:
        print(f"\n  📋 表: {t['name']} ({t['rows']} 行)")
        for col in t['columns']:
            print(f"     ├─ {col}")
        if len(t['columns']) > 20:
            print(f"     └─ ... 共 {len(t['columns'])} 列")


def main():
    print("=" * 70)
    print("  同花顺数据文件探索工具")
    print(f"  运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    all_candidates = []

    for ths_path in THS_PATHS:
        print_separator(f"扫描目录: {ths_path}")
        files = scan_directory(ths_path)
        print(f"  找到 {len(files)} 个候选文件")

        for f in files:
            analysis = analyze_file(f['path'])
            if analysis['is_sqlite'] or analysis['keywords'] or analysis['note']:
                all_candidates.append({**f, **analysis})

                # 打印高亮信息
                print(f"\n  📄 {f['rel_path']}")
                print(f"     大小: {f['size']} bytes | 修改: {f['modified']}")

                if analysis['is_sqlite']:
                    print(f"     类型: SQLite 数据库")
                    print_table_info(analysis['tables'])
                elif analysis['keywords']:
                    print(f"     关键词: {', '.join(analysis['keywords'])}")
                elif analysis['note']:
                    print(f"     {analysis['note']}")

    # 总结
    print_separator("探索总结")
    print(f"\n  扫描路径:")
    for p in THS_PATHS:
        exists = "✓ 存在" if Path(p).exists() else "✗ 不存在"
        print(f"    {exists}  {p}")

    if all_candidates:
        print(f"\n  ✅ 发现 {len(all_candidates)} 个感兴趣的数据文件:")
        print(f"\n  {'='*60}")
        print(f"  {'文件名':<40} {'大小':>8} {'类型'}")
        print(f"  {'='*60}")
        for c in sorted(all_candidates, key=lambda x: x['path']):
            ftype = "SQLite" if c['is_sqlite'] else "Text" if c['keywords'] else "Binary"
            print(f"  {c['rel_path'][:40]:<40} {c['size']:>8}  {ftype}")
    else:
        print(f"\n  ⚠️  未找到感兴趣的数据文件")
        print(f"  可能的原因:")
        print(f"  1. 同花顺安装路径不在列表中 — 请修改脚本顶部的 THS_PATHS")
        print(f"  2. 从未登录过交易账号，尚未生成数据文件")
        print(f"  3. 数据文件在非标准位置，如 AppData 目录:")
        print(f"     C:\\Users\\<用户名>\\AppData\\Local\\同花顺")
        print(f"     C:\\Users\\<用户名>\\AppData\\Roaming\\同花顺")

    print(f"\n  💡 提示:")
    print(f"  如果未找到文件，可以尝试在全盘搜索以下文件名:")
    print(f"    *USERDATA*")
    print(f"    *transaction*")
    print(f"    *stock*.db")
    print(f"    *trade*.db")
    print(f"    *position*")
    print(f"\n{'='*70}")


if __name__ == '__main__':
    main()
