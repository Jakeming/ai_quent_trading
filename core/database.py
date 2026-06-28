"""
AI 分析结果数据库 — SQLite 存储
数据库路径从环境变量 AI_QUANT_TRADING_DB 获取
"""
import sqlite3, json, time, sys, os
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List

# 从 .env 文件加载环境变量
_env_file = Path(__file__).parent.parent / ".env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())

_DB_PATH = os.environ.get("AI_QUANT_TRADING_DB", "")
if not _DB_PATH:
    _DB_PATH = str(Path(__file__).parent.parent / "data" / "ai_quant_trading.db")


def _get_conn():
    Path(_DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    """初始化数据库表"""
    conn = _get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS ai_analysis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stock_code TEXT NOT NULL,
            stock_name TEXT DEFAULT '',
            analysis_date TEXT NOT NULL,
            platform TEXT NOT NULL,
            suggestion TEXT DEFAULT '',
            overall_score REAL DEFAULT 0,
            fundamental_score REAL DEFAULT 0,
            technical_score REAL DEFAULT 0,
            sentiment_score REAL DEFAULT 0,
            reason TEXT DEFAULT '',
            risk TEXT DEFAULT '',
            raw_response TEXT DEFAULT '',
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(stock_code, analysis_date, platform)
        );
        CREATE TABLE IF NOT EXISTS aggregated_analysis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stock_code TEXT NOT NULL,
            stock_name TEXT DEFAULT '',
            analysis_date TEXT NOT NULL,
            final_suggestion TEXT DEFAULT '',
            confidence TEXT DEFAULT '',
            avg_score REAL DEFAULT 0,
            positive_count INTEGER DEFAULT 0,
            total_count INTEGER DEFAULT 0,
            method_used TEXT DEFAULT 'weighted',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(stock_code, analysis_date)
        );
        CREATE INDEX IF NOT EXISTS idx_ai_date_code ON ai_analysis(analysis_date, stock_code);
        CREATE INDEX IF NOT EXISTS idx_agg_date_code ON aggregated_analysis(analysis_date, stock_code);
    """)
    conn.commit()
    conn.close()
    init_stock_zt_table()


def save_platform_result(stock_code: str, stock_name: str, analysis_date: str,
                         platform: str, suggestion: str, overall_score: float,
                         fundamental_score: float, technical_score: float,
                         sentiment_score: float, reason: str, risk: str,
                         raw_response: str, status: str = "done"):
    """保存单个平台的分析结果"""
    conn = _get_conn()
    conn.execute("""
        INSERT OR REPLACE INTO ai_analysis
        (stock_code, stock_name, analysis_date, platform, suggestion,
         overall_score, fundamental_score, technical_score, sentiment_score,
         reason, risk, raw_response, status)
        VALUES (?,?,?,?,?, ?,?,?,?, ?,?,?,?)
    """, (stock_code, stock_name, analysis_date, platform, suggestion,
          overall_score, fundamental_score, technical_score, sentiment_score,
          reason, risk, raw_response, status))
    conn.commit()
    conn.close()


def save_aggregated_result(stock_code: str, stock_name: str, analysis_date: str,
                           final_suggestion: str, confidence: str, avg_score: float,
                           positive_count: int, total_count: int, method_used: str):
    """保存聚合结果"""
    conn = _get_conn()
    conn.execute("""
        INSERT OR REPLACE INTO aggregated_analysis
        (stock_code, stock_name, analysis_date, final_suggestion, confidence,
         avg_score, positive_count, total_count, method_used)
        VALUES (?,?,?,?,?, ?,?,?,?)
    """, (stock_code, stock_name, analysis_date, final_suggestion, confidence,
          avg_score, positive_count, total_count, method_used))
    conn.commit()
    conn.close()


def _clean_line_numbers(text: str) -> str:
    """清除 AI 回复中的引用标记，如 \\n5\\n、\\n3\\n5\\n、\\n10\\n，同时去掉残留换行"""
    if not text:
        return text
    import re
    return re.sub(r'\n\d+(?:\n\d+)*\n', '', text)


def init_stock_zt_table():
    """创建涨停数据表 stock_zt"""
    conn = _get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS stock_zt (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stock_code TEXT NOT NULL,
            stock_name TEXT NOT NULL,
            price REAL,
            change_pct REAL,
            market_cap REAL,
            circulate_ratio REAL,
            limit_fengliu_ratio REAL,
            limit_open_times INTEGER,
            limit_fengcheng_ratio REAL,
            limit_fengdan_amount REAL,
            limit_final_time TEXT,
            limit_reason_category TEXT,
            zd_change REAL,
            turnover_rate REAL,
            amount REAL,
            volume REAL,
            limit_analysis TEXT,
            lhb_info TEXT,
            limit_date TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(stock_code, limit_date)
        );
        CREATE INDEX IF NOT EXISTS idx_stock_zt_date ON stock_zt(limit_date);
        CREATE INDEX IF NOT EXISTS idx_stock_zt_code ON stock_zt(stock_code);
    """)
    conn.commit()
    conn.close()


def parse_zt_value(val):
    """解析同花顺 xls 中的数值字段，处理 % / 亿 / 万 后缀"""
    if val is None:
        return None
    val = str(val).strip().replace(",", "").replace("+", "")
    if not val or val in ("-", "--", "nan", ""):
        return None
    if val.endswith("%"):
        try:
            return round(float(val.rstrip("%")), 4)
        except:
            return None
    if val.endswith("亿"):
        try:
            return float(val.rstrip("亿")) * 1e8
        except:
            return None
    if val.endswith("万"):
        try:
            return float(val.rstrip("万")) * 1e4
        except:
            return None
    try:
        return float(val)
    except:
        return None


def _clean_col_name(name):
    """去掉列名中的 [YYYYMMDD] 后缀"""
    import re
    return re.sub(r'\[\d{8}\]', '', name).strip()


def import_zt_from_xls(file_path):
    """解析一个同花顺 xls 文件并导入 stock_zt 表，返回导入统计"""
    import pandas as pd
    from pathlib import Path

    fpath = Path(file_path)
    if not fpath.exists():
        return {"success": False, "error": "file not found: " + file_path}

    df = pd.read_csv(str(fpath), sep='\t', encoding='gb18030')
    if df.empty:
        return {"success": False, "error": "empty file"}

    col_map = {c: _clean_col_name(c) for c in df.columns}
    df.rename(columns=col_map, inplace=True)

    if "代码" not in df.columns or "涨停日期" not in df.columns:
        return {"success": False, "error": "missing required columns: 代码 or 涨停日期"}

    col_mapping = {
        "代码": "stock_code", "名称": "stock_name", "价格": "price",
        "涨幅": "change_pct", "流通市值": "market_cap",
        "流通股合计占总股本比例": "circulate_ratio",
        "涨停封流比": "limit_fengliu_ratio",
        "涨停开板次数": "limit_open_times",
        "涨停封成比": "limit_fengcheng_ratio",
        "涨停封单额": "limit_fengdan_amount",
        "最终涨停时间": "limit_final_time",
        "涨停原因类别": "limit_reason_category",
        "涨跌": "zd_change", "换手%": "turnover_rate",
        "成交额": "amount", "成交量": "volume",
        "涨停分析": "limit_analysis", "龙虎榜": "lhb_info",
        "涨停日期": "limit_date",
    }

    conn = _get_conn()
    inserted = 0

    for _, row in df.iterrows():
        try:
            code = str(row.get("代码", "")).strip()
            date = str(row.get("涨停日期", "")).strip()
            if not code or not date:
                continue
            vals = {db_col: row.get(src_col) for src_col, db_col in col_mapping.items()}
            conn.execute("""
                INSERT OR REPLACE INTO stock_zt
                (stock_code, stock_name, price, change_pct, market_cap,
                 circulate_ratio, limit_fengliu_ratio, limit_open_times,
                 limit_fengcheng_ratio, limit_fengdan_amount, limit_final_time,
                 limit_reason_category, zd_change, turnover_rate, amount, volume,
                 limit_analysis, lhb_info, limit_date)
                VALUES (?,?,?,?,?, ?,?,?,?,?, ?,?,?,?,?, ?,?,?,?)
            """, (
                code,
                str(vals.get("stock_name", "")),
                parse_zt_value(vals.get("price")),
                parse_zt_value(vals.get("change_pct")),
                parse_zt_value(vals.get("market_cap")),
                parse_zt_value(vals.get("circulate_ratio")),
                parse_zt_value(vals.get("limit_fengliu_ratio")),
                int(parse_zt_value(vals.get("limit_open_times")) or 0),
                parse_zt_value(vals.get("limit_fengcheng_ratio")),
                parse_zt_value(vals.get("limit_fengdan_amount")),
                str(vals.get("limit_final_time", "")),
                str(vals.get("limit_reason_category", "")),
                parse_zt_value(vals.get("zd_change")),
                parse_zt_value(vals.get("turnover_rate")),
                parse_zt_value(vals.get("amount")),
                parse_zt_value(vals.get("volume")),
                str(vals.get("limit_analysis", "")),
                str(vals.get("lhb_info", "")),
                date,
            ))
            inserted += 1
        except:
            pass

    conn.commit()
    conn.close()
    # 自动拆分 stock_code 为 stock_type + code
    try:
        split_stock_zt_code()
    except:
        pass
    return {"success": True, "inserted": inserted, "file_name": fpath.name}


def split_stock_zt_code():
    """将 stock_zt 表中 stock_code 从 'SZ000695' 拆分为 stock_type='SZ', code='000695'"""
    import re
    conn = _get_conn()

    # 添加新列（若不存在）
    existing = [c["name"] for c in conn.execute("PRAGMA table_info(stock_zt)").fetchall()]
    if "stock_type" not in existing:
        conn.execute("ALTER TABLE stock_zt ADD COLUMN stock_type TEXT DEFAULT ''")
    if "code" not in existing:
        conn.execute("ALTER TABLE stock_zt ADD COLUMN code TEXT DEFAULT ''")

    rows = conn.execute("SELECT id, stock_code FROM stock_zt WHERE stock_type='' OR code=''").fetchall()
    updated = 0
    errors = []

    for r in rows:
        sc = r["stock_code"]
        m = re.match(r'^([A-Z]{2})(\d{6})$', sc)
        if m:
            conn.execute("UPDATE stock_zt SET stock_type=?, code=? WHERE id=?",
                         (m.group(1), m.group(2), r["id"]))
            updated += 1
        else:
            errors.append(sc)

    conn.commit()
    conn.close()
    return {"success": True, "updated": updated, "errors": errors, "total": len(rows)}


def get_stock_analysis(stock_code: str, analysis_date: str) -> Optional[Dict]:
    """获取某只股票的完整分析结果"""
    conn = _get_conn()
    agg = conn.execute(
        "SELECT * FROM aggregated_analysis WHERE stock_code=? AND analysis_date=?",
        (stock_code, analysis_date)).fetchone()
    rows = conn.execute(
        "SELECT * FROM ai_analysis WHERE stock_code=? AND analysis_date=? ORDER BY platform",
        (stock_code, analysis_date)).fetchall()
    conn.close()

    if not agg and not rows:
        return None

    platforms = []
    for r in rows:
        plat = {
            "name": r["platform"],
            "suggestion": r["suggestion"],
            "detail": {
                "overall_score": r["overall_score"],
                "fundamental_score": r["fundamental_score"],
                "technical_score": r["technical_score"],
                "sentiment_score": r["sentiment_score"],
                "risk": _clean_line_numbers(r["risk"]),
            },
            "reason": _clean_line_numbers(r["reason"]),
        }
        # 如果 detail 为空但 reason 包含 JSON，尝试解析
        if not r["overall_score"] and r["reason"] and r["reason"].strip().startswith("{"):
            try:
                sys.path.insert(0, str(Path(__file__).parent.parent))
                from ai.decision_maker import parse_json_from_response
                parsed = parse_json_from_response(r["reason"])
                if parsed and "candidates" in parsed and len(parsed["candidates"]) > 0:
                    c = parsed["candidates"][0]
                    plat["detail"] = {
                        "overall_score": c.get("overall_score", 0),
                        "fundamental_score": c.get("fundamental_score", 0),
                        "technical_score": c.get("technical_score", 0),
                        "sentiment_score": c.get("sentiment_score", 0),
                        "risk": _clean_line_numbers(c.get("risk", "")),
                    }
                    clean_reason = c.get("reason", "").strip()
                    if clean_reason:
                        plat["reason"] = _clean_line_numbers(clean_reason)
                    clean_sug = c.get("suggestion", "").strip()
                    if clean_sug:
                        plat["suggestion"] = clean_sug
            except Exception:
                pass
        platforms.append(plat)

    if agg:
        return {
            "status": "completed",
            "platforms": platforms,
            "aggregated": {
                "final_suggestion": agg["final_suggestion"],
                "confidence": agg["confidence"],
                "avg_score": agg["avg_score"],
                "positive_count": agg["positive_count"],
                "total_count": agg["total_count"],
                "method_used": agg["method_used"],
            },
        }

    # 即使没有聚合记录，如果全部5平台都完成，返回完成状态
    if len(rows) >= 5 and all(r["status"] == "done" for r in rows):
        scores = [r["overall_score"] for r in rows]
        positive = sum(1 for r in rows if r["suggestion"] in ("强烈推荐", "推荐"))
        avg = sum(scores) / len(scores) if scores else 0
        sug = "买入" if avg >= 65 else "观望" if avg >= 50 else "不买入"
        conf = "高" if avg >= 80 or avg < 40 else "中"
        return {
            "status": "completed",
            "platforms": platforms,
            "aggregated": {
                "final_suggestion": sug,
                "confidence": conf,
                "avg_score": round(avg, 1),
                "positive_count": positive,
                "total_count": len(rows),
                "method_used": "weighted",
            },
        }

    return {"status": "running", "platforms": platforms, "aggregated": {}}


def get_stock_status(stock_code: str, analysis_date: str) -> Dict:
    """获取某只股票各平台分析状态"""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT platform, status FROM ai_analysis WHERE stock_code=? AND analysis_date=?",
        (stock_code, analysis_date)).fetchall()
    agg = conn.execute(
        "SELECT 1 FROM aggregated_analysis WHERE stock_code=? AND analysis_date=?",
        (stock_code, analysis_date)).fetchone()
    conn.close()

    platform_status = {}
    for r in rows:
        platform_status[r["platform"]] = r["status"]

    all_done = len(rows) >= 5 and all(r["status"] == "done" for r in rows)
    if agg or all_done:
        return {"status": "completed", "platform_status": platform_status}
    elif rows:
        return {"status": "running", "platform_status": platform_status}
    return {"status": "none", "platform_status": {}}


def set_platform_status(stock_code: str, analysis_date: str,
                        platform: str, status: str):
    conn = _get_conn()
    conn.execute(
        "UPDATE ai_analysis SET status=? WHERE stock_code=? AND analysis_date=? AND platform=?",
        (status, stock_code, analysis_date, platform))
    conn.commit()
    conn.close()


def get_stocks_with_status(analysis_date: str) -> List[Dict]:
    conn = _get_conn()
    agg_rows = conn.execute(
        (analysis_date,)).fetchall()
    conn.close()
    return [dict(r) for r in agg_rows]


def init_platform_records(stock_code: str, stock_name: str, analysis_date: str, platforms: list):
    """为某只股票初始化所有平台的 AI 分析记录（status=pending）"""
    conn = _get_conn()
    for plat in platforms:
        conn.execute("""
            INSERT OR IGNORE INTO ai_analysis
            (stock_code, stock_name, analysis_date, platform,
             overall_score, fundamental_score, technical_score, sentiment_score,
             reason, risk, raw_response, status)
            VALUES (?,?,?,?, 0,0,0,0, '', '', '', 'pending')
        """, (stock_code, stock_name, analysis_date, plat))
    conn.commit()
    conn.close()