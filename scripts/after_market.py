"""
收盘后数据自动采集脚本
15:30 定时触发

流程:
  1. 同花顺导出(如有) → 61只真实数据
  2. 无导出时 mootdx 扫描 → 50只估算
  3. 五维筛选 → 保存 → 摘要
"""
import sys, os, json, time
from datetime import datetime
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

try:
    from loguru import logger
    HAS_LOGURU = True
except ImportError:
    HAS_LOGURU = False
    import logging
    logger = logging.getLogger("after_market")
    logger.setLevel(logging.INFO)

today = datetime.now().strftime("%Y-%m-%d")
timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def setup_logging():
    log_dir = Path(ROOT) / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"after_market_{today}.log"
    if HAS_LOGURU:
        logger.remove()
        logger.add(str(log_file), format="{time:HH:mm:ss} | {level:<7} | {message}",
                   level="DEBUG", rotation="30 days", encoding="utf-8")
        logger.add(lambda msg: print(msg, end=""), format="{message}", level="INFO", colorize=False)
    else:
        fh = logging.FileHandler(str(log_file), encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s"))
        logger.addHandler(fh)
        sh = logging.StreamHandler()
        sh.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(sh)
    return log_file


def fetch_with_retry(max_retries=3, retry_delay=5):
    from backtest.data_fetcher import fetch_limit_up_history
    for attempt in range(1, max_retries + 1):
        try:
            result = fetch_limit_up_history(today)
            if result:
                return result
            if attempt < max_retries:
                logger.warning(f"mootdx 无数据 (attempt {attempt}/{max_retries}), {retry_delay}s后重试...")
                time.sleep(retry_delay)
        except Exception as e:
            logger.warning(f"mootdx 异常 (attempt {attempt}/{max_retries}): {e}")
            if attempt < max_retries:
                time.sleep(retry_delay)
    return []


def get_primary_data():
    """同花顺为主, mootdx为辅"""
    from backtest.data_fetcher import try_parse_thsz_xls
    thsz_dir = Path(ROOT) / "data" / "thsz_export"
    if thsz_dir.exists():
        xls_files = sorted(thsz_dir.glob("*.xls"), key=lambda f: f.stat().st_mtime, reverse=True)
        if xls_files:
            latest = xls_files[0]
            logger.info(f"同花顺文件: {latest.name}")
            thsz_data = try_parse_thsz_xls(str(latest))
            if thsz_data:
                candidates = []
                for code, t in thsz_data.items():
                    candidates.append({
                        "stock_code": code, "stock_name": t["stock_name"],
                        "limit_up_date": today, "change_pct": t["change_pct"],
                        "current_price": t["current_price"],
                        "turnover_rate": t["turnover_rate"],
                        "volume_ratio": 1.0, "continuous_limit_up": 1,
                        "first_limit_up_time": "09:30:00",
                        "market_cap": round(t["circ_mcap_yuan"] / 1e8, 2),
                        "circulating_market_value": round(t["circ_mcap_yuan"] / 1e8, 2),
                        "volume_shares": t["volume_shares"] // 100,
                        "amount_yuan": t["amount_yuan"],
                        "buy_volume": 0, "sell_volume": 0, "buy_sell_ratio": 1.0,
                        "thsz_enriched": True,
                    })
                logger.success(f"同花顺: {len(candidates)} 只 (真实数据)")
                return candidates, True
    logger.info("无同花顺文件, 使用 mootdx 估算")
    stocks = fetch_with_retry()
    return stocks, False


def save_results(stocks, candidates, passed, summary_path=None):
    cache_dir = Path(ROOT) / "data" / "history_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    p1 = cache_dir / f"limit_up_{today}.json"
    p1.write_text(json.dumps(stocks, ensure_ascii=False, indent=2), encoding="utf-8")
    p2 = cache_dir / f"enriched_{today}.json"
    p2.write_text(json.dumps(candidates, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info(f"已保存: {p1.name} ({len(stocks)}条)")
    logger.info(f"已保存: {p2.name} ({len(candidates)}条)")
    if summary_path:
        Path(summary_path).parent.mkdir(parents=True, exist_ok=True)
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write(f"AI 量化交易系统 - 收盘数据采集报告\n")
            f.write(f"交易日: {today}\n{'='*50}\n\n")
            f.write(f"涨停: {len(stocks)}  |  通过五维筛选: {len(passed)}\n\n")
            if passed:
                f.write(f"{'代码':>6}  {'名称':<8}  {'涨幅':>5}  {'换手率':>6}  {'流通市值':>7}\n")
                f.write("-"*40+"\n")
                for s in passed:
                    tag = "V" if s.get("thsz_enriched") else "~"
                    f.write(f"{tag}{s['stock_code']:>6}  {s['stock_name']:<8}  +{s['change_pct']:>4.1f}%  "
                           f"{s['turnover_rate']:>5.1f}%  {s['market_cap']:>6.1f}亿\n")
        logger.info(f"摘要: {summary_path}")


def main():
    log_file = setup_logging()
    logger.info("="*60)
    logger.info(f"AI 量化交易系统 - 收盘采集")
    logger.info(f"日期: {today}  日志: {log_file.name}")
    logger.info("="*60)

    # Step 1: 获取数据 (同花顺优先)
    logger.info("")
    logger.info("--- Step 1: 获取涨停数据 ---")
    candidates, has_thsz = get_primary_data()
    if not candidates:
        logger.warning("无数据"); return
    source = "同花顺" if has_thsz else "mootdx估算"
    logger.success(f"{source}: {len(candidates)} 只")
    stocks = candidates

    # Step 2: 五维筛选
    logger.info("")
    logger.info("--- Step 2: 五维筛选 ---")
    from strategy.double_board_strategy import screen_stocks, ScreeningCriteria
    passed = screen_stocks(candidates, ScreeningCriteria())
    logger.info(f"通过: {len(passed)}/{len(candidates)}")
    for s in passed:
        logger.info(f"  {s['stock_code']} {s['stock_name']} +{s['change_pct']}%  "
                   f"换手{s['turnover_rate']}% 市值{s['market_cap']}亿")

    # Step 3: 保存
    logger.info("")
    logger.info("--- Step 3: 保存 ---")
    summary_path = Path(ROOT) / "data" / "summary" / f"after_market_summary_{today}.txt"
    save_results(stocks, candidates, passed, str(summary_path))

    # Done
    logger.info("")
    logger.info("="*60)
    logger.success(f"完成 | 涨停{len(stocks)} -> 候选{len(passed)}")
    if passed:
        logger.info("")
        logger.info("=== 明日关注 ===")
        for s in passed:
            logger.info(f"  {s['stock_code']} {s['stock_name']} +{s['change_pct']}%  "
                       f"换手{s['turnover_rate']}% 市值{s['market_cap']}亿")
    logger.info("")
    logger.info(f"日志: {log_file}")
    logger.info(f"摘要: {summary_path}")
    logger.info("="*60)


if __name__ == "__main__":
    main()