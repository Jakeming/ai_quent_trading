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
    text = re.sub(r'\n\d+(?:\n\d+)*\n', '', text)
    return text
    return re.sub(r'\n\d+(?:\n\d+)*\n', '\n', text)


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

    # 如果agg存在且平台数>=5 → 完成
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
        "SELECT * FROM aggregated_analysis WHERE analysis_date=? ORDER BY avg_score DESC",
        (analysis_date,)).fetchall()
    conn.close()
    return [dict(r) for r in agg_rows]
