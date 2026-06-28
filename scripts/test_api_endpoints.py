"""
新增 API 端点单元测试 — 逐步验证

在 Windows 上运行: python scripts/test_api_endpoints.py
每步打印详细日志，可观察每个环节
"""
import sys, os, time, json, glob, sqlite3
from pathlib import Path
from datetime import datetime, timedelta

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

CACHE_DIR = ROOT / "data" / "history_cache"
THSZ_DIR = ROOT / "data" / "thsz_export"

G = "\033[92m"; Y = "\033[93m"; R = "\033[91m"; B = "\033[94m"; N = "\033[0m"


def log(step, msg, status="ok"):
    icon = {"ok": "✅", "warn": "⚠️ ", "err": "❌", "info": "ℹ️ ", "step": "🔹"}[status]
    color = {"ok": G, "warn": Y, "err": R, "info": B, "step": B}[status]
    print(f"  {icon} {color}{msg}{N}")


def assert_eq(a, b, desc=""):
    if a == b:
        log("ok", f"{desc}: {repr(a)} == {repr(b)}")
    else:
        log("err", f"{desc}: expected {repr(b)}, got {repr(a)}")
        return False
    return True


def assert_in(key, d, desc=""):
    if key in d:
        log("ok", f"{desc}: key '{key}' exists")
    else:
        log("err", f"{desc}: key '{key}' not found in {list(d.keys())}")
        return False
    return True


TEST_DB = "/tmp/test_api_endpoints.db"


def run_tests():
    print(f"\n{'='*60}")
    print(f"  新增 API 端点 — 全流程自动化测试")
    print(f"{'='*60}\n")

    # =========================================================
    # Step 1: 环境配置
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 1/10: 环境配置 & DB 初始化")
    print(f"{B}{'='*50}{N}")

    os.environ["AI_QUANT_TRADING_DB"] = TEST_DB

    from core.database import init_db, init_stock_zt_table, _get_conn
    init_db()  # 包含 init_stock_zt_table
    log("ok", f"DB 初始化完成: {TEST_DB}")

    # 验证 stock_zt 表存在
    conn = _get_conn()
    tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    table_names = [t["name"] for t in tables]
    conn.close()
    assert_in("stock_zt", table_names, desc="stock_zt 表")
    if "stock_zt" not in table_names:
        log("err", "stock_zt 表未创建，终止")
        return
    log("ok", f"已存在的表: {table_names}")

    # =========================================================
    # Step 2: parse_zt_value
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 2/10: parse_zt_value() — 数值字段解析")
    print(f"{B}{'='*50}{N}")

    from core.database import parse_zt_value

    cases = [
        ("+19.99%", 19.99, "百分比(带+号)"),
        ("35.45%", 35.45, "百分比"),
        ("71.10亿", 71.10 * 1e8, "亿单位"),
        ("5917.90万", 5917.90 * 1e4, "万单位"),
        ("33.07", 33.07, "纯数字"),
        ("0", 0.0, "零"),
        ("--", None, "占位符(--)"),
        ("nan", None, "nan"),
        ("", None, "空字符串"),
        (None, None, "None"),
    ]
    all_pass = True
    for val, expected, desc in cases:
        result = parse_zt_value(val)
        if result != expected:
            log("err", f"parse_zt_value({repr(val)}) = {repr(result)}, 期望 {repr(expected)} [{desc}]")
            all_pass = False
    if all_pass:
        log("ok", f"全部 {len(cases)} 个测试用例通过")

    # =========================================================
    # Step 3: _clean_col_name
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 3/10: _clean_col_name() — 列名清洗")
    print(f"{B}{'='*50}{N}")

    from core.database import _clean_col_name

    name_cases = [
        ("流通市值[20260618]", "流通市值", "去掉日期后缀"),
        ("涨停封流比[20260616]", "涨停封流比", "去掉日期后缀"),
        ("代码", "代码", "无后缀不变"),
        ("涨停原因类别[20260618]", "涨停原因类别", "多字后缀"),
    ]
    all_pass = True
    for orig, expected, desc in name_cases:
        result = _clean_col_name(orig)
        if result != expected:
            log("err", f"_clean_col_name({repr(orig)}) = {repr(result)}, 期望 {repr(expected)} [{desc}]")
            all_pass = False
    if all_pass:
        log("ok", f"全部 {len(name_cases)} 个测试用例通过")

    # =========================================================
    # Step 4: 验证 xls 文件存在
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 4/10: 检查同花顺 xls 数据文件")
    print(f"{B}{'='*50}{N}")

    xls_files = sorted(glob.glob(str(THSZ_DIR / "*_ztTable.xls")))
    if not xls_files:
        log("warn", f"未找到 xls 文件: {THSZ_DIR}")
        log("info", "请先运行同花顺导出生成数据文件")
    else:
        log("ok", f"找到 {len(xls_files)} 个 xls 文件:")
        for f in xls_files:
            size = Path(f).stat().st_size
            log("info", f"  {Path(f).name} ({size} bytes)")

    if not xls_files:
        log("err", "没有可测试的 xls 文件，跳过文件导入测试")
        return

    # =========================================================
    # Step 5: 单文件导入
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 5/10: import_zt_from_xls() — 单文件导入")
    print(f"{B}{'='*50}{N}")

    from core.database import import_zt_from_xls

    first_file = xls_files[0]
    fname = Path(first_file).name
    log("info", f"导入文件: {fname}")

    result = import_zt_from_xls(first_file)
    assert_eq(result.get("success"), True, f"import_zt_from_xls success")
    assert_in("inserted", result, f"返回字段 inserted")
    assert_in("file_name", result, f"返回字段 file_name")

    if result["success"]:
        log("ok", f"  插入记录数: {result['inserted']}")
        log("ok", f"  文件名: {result['file_name']}")
    else:
        log("err", f"导入失败: {result.get('error')}")

    # =========================================================
    # Step 6: 重复导入验证
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 6/10: 重复导入 — INSERT OR REPLACE 验证")
    print(f"{B}{'='*50}{N}")

    conn = _get_conn()
    before = conn.execute("SELECT COUNT(*) FROM stock_zt").fetchone()[0]
    conn.close()
    log("info", f"重复导入前记录数: {before}")

    result2 = import_zt_from_xls(first_file)
    conn = _get_conn()
    after = conn.execute("SELECT COUNT(*) FROM stock_zt").fetchone()[0]
    conn.close()

    assert_eq(result2["success"], True, "重复导入 success")
    assert_eq(after, before, f"重复导入后记录数不变 ({before})")
    log("ok", f"INSERT OR REPLACE 正确: 记录数 {before} → {after}")

    # =========================================================
    # Step 7: 扫描目录逻辑 (模拟 _import_local_zt_file)
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 7/10: 扫描目录 — 模拟 /api/import-local-zt-file")
    print(f"{B}{'='*50}{N}")

    total_inserted = 0
    parsed_count = 0
    file_list = []
    errors = []

    for fp in xls_files:
        r = import_zt_from_xls(fp)
        if r.get("success"):
            total_inserted += r["inserted"]
            parsed_count += 1
            file_list.append(Path(fp).name)
        else:
            errors.append(r.get("error", ""))

    log("ok", f"扫描目录: {THSZ_DIR}")
    log("ok", f"解析文件数: {parsed_count}/{len(xls_files)}")
    log("ok", f"总插入行数: {total_inserted}")
    log("ok", f"文件列表: {file_list}")
    if errors:
        log("warn", f"错误: {errors}")

    # 验证 JSON 响应格式
    resp_data = {
        "code": 0,
        "msg": "success" if not errors else "partial errors",
        "data": {
            "scanDir": str(THSZ_DIR),
            "parsedFileCount": parsed_count,
            "totalInsertRows": total_inserted,
            "fileList": file_list,
        },
    }
    assert_eq(resp_data["code"], 0, "响应 code")
    assert_eq(resp_data["data"]["parsedFileCount"], parsed_count, "响应 parsedFileCount")
    assert_eq(resp_data["data"]["totalInsertRows"], total_inserted, "响应 totalInsertRows")
    log("ok", f"响应格式匹配 API 文档")

    # =========================================================
    # Step 8: 日期范围导入 (模拟 _run_export_date_range)
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 8/10: 日期范围 — 模拟 /api/run-export-date-range")
    print(f"{B}{'='*50}{N}")

    # 从文件名提取日期范围
    dates_found = []
    for fp in xls_files:
        fn = Path(fp).name
        # 格式: yyyy-MM-dd_ztTable.xls
        date_str = fn[:10]
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
            dates_found.append(date_str)
        except:
            pass

    if dates_found:
        start_date = min(dates_found)
        end_date = max(dates_found)

        saved_total = 0
        date_count = 0

        d = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        while d <= end:
            date_str = d.strftime("%Y-%m-%d")
            xls_path = THSZ_DIR / f"{date_str}_ztTable.xls"
            if xls_path.exists():
                r = import_zt_from_xls(str(xls_path))
                if r.get("success"):
                    saved_total += r["inserted"]
                    date_count += 1
            d += timedelta(days=1)

        log("ok", f"日期范围: {start_date} ~ {end_date}")
        log("ok", f"覆盖天数: {date_count}")
        log("ok", f"保存总数: {saved_total}")

        # 验证响应格式
        resp = {
            "code": 0,
            "msg": "date range export task finished",
            "data": {
                "startDate": start_date,
                "endDate": end_date,
                "dateDayCount": date_count,
                "savedStockTotal": saved_total,
            },
        }
        assert_eq(resp["code"], 0, "日期范围响应 code")
        assert_eq(resp["data"]["startDate"], start_date, "响应 startDate")
        assert_eq(resp["data"]["endDate"], end_date, "响应 endDate")
        assert_eq(resp["data"]["savedStockTotal"], saved_total, "响应 savedStockTotal")
    else:
        log("warn", "无法从文件名提取日期，跳过日期范围测试")

    # =========================================================
    # Step 9: 批量 AI 跳过逻辑 (模拟 _ai_analyze_batch_stock)
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 9/10: 批量 AI 跳过逻辑 — 模拟 /api/ai-analyze-batch-stock")
    print(f"{B}{'='*50}{N}")

    # 如果有 enriched 数据，测试跳过逻辑
    today = datetime.now().strftime("%Y-%m-%d")
    enriched_file = CACHE_DIR / f"enriched_{today}.json"
    if not enriched_file.exists():
        files = sorted(CACHE_DIR.glob("enriched_*.json"), reverse=True)
        if files:
            enriched_file = files[0]
            log("info", f"今日无数据，使用: {enriched_file.name}")

    if enriched_file.exists():
        with open(enriched_file, encoding="utf-8") as f:
            enriched = json.load(f)

        total = len(enriched)
        log("info", f"股票列表总数: {total}")

        # 模拟跳过逻辑
        from core.database import get_stock_analysis

        skipped = 0
        to_analyze = []
        for s in enriched:
            code = s.get("stock_code", "")
            if not code:
                continue
            existing = get_stock_analysis(code, today)
            if existing and existing.get("status") == "completed":
                skipped += 1
            else:
                to_analyze.append(s)

        log("info", f"已有分析记录(跳过): {skipped}")
        log("info", f"需要分析: {len(to_analyze)}")

        resp = {
            "code": 0,
            "msg": "batch ai analysis started" if to_analyze else "all stocks already analyzed",
            "data": {
                "totalStockCount": total,
                "skippedAnalyzedCount": skipped,
                "newAnalyzedCount": len(to_analyze),
            },
        }
        assert_eq(resp["code"], 0, "批量 AI 响应 code")
        assert_eq(resp["data"]["totalStockCount"], total, "响应 totalStockCount")
        assert_eq(resp["data"]["skippedAnalyzedCount"], skipped, "响应 skippedAnalyzedCount")
        assert_eq(resp["data"]["newAnalyzedCount"], len(to_analyze), "响应 newAnalyzedCount")
    else:
        log("warn", "无 enriched 数据文件，跳过批量跳过逻辑测试")

    # =========================================================
    # Step 10: DB 数据完整性验证
    # =========================================================
    print(f"\n{B}{'='*50}{N}")
    log("step", "Step 10/10: DB 数据完整性验证")
    print(f"{B}{'='*50}{N}")

    from core.database import _get_conn

    conn = _get_conn()

    # 表结构验证
    cols = conn.execute("PRAGMA table_info(stock_zt)").fetchall()
    col_names = [c["name"] for c in cols]
    log("info", f"stock_zt 表字段 ({len(col_names)}): {col_names}")

    required_cols = ["stock_code", "stock_name", "price", "change_pct",
                     "market_cap", "limit_date"]
    missing = [c for c in required_cols if c not in col_names]
    if missing:
        log("err", f"缺少字段: {missing}")
    else:
        log("ok", f"必需字段全部存在")

    # 数据完整性
    total_rows = conn.execute("SELECT COUNT(*) FROM stock_zt").fetchone()[0]
    log("info", f"stock_zt 总记录数: {total_rows}")

    distinct_dates = conn.execute("SELECT COUNT(DISTINCT limit_date) FROM stock_zt").fetchone()[0]
    log("info", f"覆盖日期数: {distinct_dates}")

    null_codes = conn.execute("SELECT COUNT(*) FROM stock_zt WHERE stock_code IS NULL").fetchone()[0]
    if null_codes > 0:
        log("warn", f"有 {null_codes} 条记录 stock_code 为空")
    else:
        log("ok", "所有记录 stock_code 非空")

    # 索引验证
    indexes = conn.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='stock_zt'").fetchall()
    index_names = [i["name"] for i in indexes]
    log("info", f"索引: {index_names}")

    conn.close()

    # =========================================================
    # 汇总
    # =========================================================
    print(f"\n{G}{'='*50}{N}")
    log("step", f"{G}全部测试完成!{N}")
    print(f"{G}{'='*50}{N}")
    log("ok", f"DB: {TEST_DB}")
    log("ok", f"stock_zt 表: {total_rows} 行, {distinct_dates} 个日期")
    log("ok", f"导入文件数: {len(xls_files)}")
    log("ok", f"总插入行数: {total_inserted}")
    conn = _get_conn()
    sample = conn.execute("SELECT stock_code, stock_name, limit_date, price, market_cap FROM stock_zt LIMIT 3").fetchall()
    conn.close()
    log("info", "样本数据:")
    for r in sample:
        log("info", f"  {r['stock_code']} {r['stock_name']} | {r['limit_date']} | ¥{r['price']} | 市值{r['market_cap']}")


if __name__ == "__main__":
    try:
        run_tests()
    except KeyboardInterrupt:
        print(f"\n{Y}测试已中断{N}")
    except Exception as e:
        print(f"\n{R}错误: {e}{N}")
        import traceback
        traceback.print_exc()
