"""
AI 量化交易系统 — 模块测试
运行: python -m pytest tests/ -v
或:   python tests/test_modules.py
"""
import sys, os, json, time, tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = Path(__file__).parent.parent


def log(name, status, reason=""):
    mark = "PASS" if status else "FAIL"
    print(f"  [{mark}] {name}" + (f" — {reason}" if reason else ""))


def test_event_bus():
    """测试事件总线：发布/订阅/一次性/历史记录"""
    print("\n--- 事件总线 ---")
    from core.event_bus import EventBus
    bus = EventBus()
    results = []

    def handler(data):
        results.append(data)

    bus.on("test.event", handler)
    bus.emit("test.event", {"key": "value"})
    log("事件发布与接收", results == [{"key": "value"}],
        f"收到 {len(results)} 条")
    results.clear()

    bus.once("test.once", handler)
    bus.emit("test.once", 1)
    bus.emit("test.once", 2)
    log("一次性监听(only first)", results == [1],
        f"收到 {len(results)} 条(应为1)")

    history = bus.get_history("test.event")
    log("事件历史记录", len(history) >= 1,
        f"{len(history)} 条记录")

    bus.off("test.event", handler)
    bus.emit("test.event", "should_not_appear")
    log("取消监听", len(results) == 1,
        "移除后未收到新事件")


def test_state_machine():
    """测试状态机：状态转换/非法转换/状态查询"""
    print("\n--- 状态机 ---")
    from core.state_machine import SystemState, system_state

    system_state.reset()
    log("初始状态", system_state.state == SystemState.IDLE,
        f"当前: {system_state.state.value}")

    ok = system_state.transition(SystemState.PRE_MARKET)
    log("合法转换(IDLE->PRE_MARKET)", ok,
        f"当前: {system_state.state.value}")

    ok = system_state.transition(SystemState.IDLE)
    log("非法转换(PRE_MARKET->IDLE)", not ok,
        "应拒绝回退")

    ok = system_state.transition(SystemState.ACTIVE_TRADING)
    log("跨步转换(PRE_MARKET->ACTIVE_TRADING)", not ok,
        "应拒绝跳跃")

    from core.state_machine import StockState, stock_states
    stock_states.add_candidate("600519", "贵州茅台")
    s = stock_states.get_stock("600519")
    log("添加候选股", s is not None,
        f"状态: {s}")

    stock_states.transition("600519", StockState.CANDIDATE)
    stocks = stock_states.get_stocks_by_state(StockState.CANDIDATE)
    log("按状态查询", any(s.code == "600519" for s in stocks),
        f"找到 {len(stocks)} 只")


def test_screening():
    """测试五维筛选逻辑"""
    print("\n--- 五维筛选 ---")
    from strategy.double_board_strategy import screen_stocks, ScreeningCriteria

    # 合格数据
    good = {
        "stock_code": "600519", "stock_name": "贵州茅台",
        "first_limit_up_time": "09:45:00", "market_cap": 200,
        "turnover_rate": 5, "is_st": False, "continuous_limit_up": 1,
    }
    # 不合格：市值太小
    small = dict(good, stock_code="000001", stock_name="小盘",
                 market_cap=5)
    # 不合格：换手率太高
    high_turn = dict(good, stock_code="000002", stock_name="高换手",
                     turnover_rate=20)
    # 不合格：封板太晚
    late = dict(good, stock_code="000003", stock_name="晚封板",
                first_limit_up_time="14:00:00")

    criteria = ScreeningCriteria()
    passed = screen_stocks([good, small, high_turn, late], criteria)
    log("筛选合格股通过", len(passed) == 1,
        f"通过 {len(passed)}/4 (应只有贵州茅台通过)")

    # 不含封板时间
    no_time = dict(good, first_limit_up_time=None)
    passed2 = screen_stocks([no_time], criteria)
    log("无封板时间", len(passed2) == 1,
        "封板时间为空视为通过")


def test_data_fetcher_thsz():
    """测试同花顺XLS解析"""
    print("\n--- 同花顺数据解析 ---")
    from backtest.data_fetcher import try_parse_thsz_xls

    xls_path = ROOT / "data" / "thsz_export"
    xls_files = list(xls_path.glob("*.xls"))
    if not xls_files:
        log("找到同花顺文件", False, "thsz_export 目录无文件")
        return

    data = try_parse_thsz_xls(str(xls_files[0]))
    log("解析同花顺文件", data and len(data) > 0,
        f"解析到 {len(data) if data else 0} 只股票")

    if data:
        sample = list(data.values())[0]
        has_turnover = sample.get("turnover_rate", 0) > 0
        has_mcap = sample.get("circ_mcap_yuan", 0) > 0
        log("包含换手率", has_turnover,
            f"换手率: {sample.get('turnover_rate')}%")
        log("包含流通市值", has_mcap,
            f"流通市值: {sample.get('circ_mcap_yuan', 0)/1e8:.1f}亿")


def test_merge_thsz_mootdx():
    """"测试同花顺与mootdx数据合并"""
    print("\n--- 数据合并 ---")
    from backtest.data_fetcher import merge_thsz_into_mootdx

    mock_mootdx = [{"stock_code": "600519", "stock_name": "贵州茅台",
                    "market_cap": 100, "turnover_rate": 3.0}]
    mock_thsz = {"600519": {"turnover_rate": 2.5,
                            "circ_mcap_yuan": 20000000000,
                            "total_mcap_yuan": 25000000000,
                            "stock_name": "贵州茅台", "stock_code": "600519",
                            "change_pct": 10.0, "current_price": 200,
                            "amount_yuan": 5000000000,
                            "volume_shares": 10000000}}

    merged = merge_thsz_into_mootdx(mock_mootdx, mock_thsz)
    log("合并后数量", len(merged) >= 1, f"{len(merged)} 只")
    if merged:
        s = merged[0]
        tsz = s.get("thsz_enriched")
        mcap_ok = abs(s.get("market_cap", 0) - 200) < 1
        log("覆盖流通市值", mcap_ok, f"{s.get('market_cap')}亿")
        log("标记为同花顺数据", tsz, f"thsz_enriched={tsz}")


def test_ai_opinion_aggregation():
    """测试AI意见聚合"""
    print("\n--- AI意见聚合 ---")
    from ai.decision_maker import AiOpinion, aggregate_weighted, aggregate_majority

    opinions = [
        AiOpinion(platform="deepseek", stock_code="600519",
                  suggestion="强烈推荐", score=95, reason="强势突破"),
        AiOpinion(platform="kimi", stock_code="600519",
                  suggestion="推荐", score=75, reason="量价配合"),
        AiOpinion(platform="tongyi", stock_code="600519",
                  suggestion="中性", score=50, reason="观望"),
    ]

    weighted = aggregate_weighted(opinions)
    log("加权聚合", weighted.final_suggestion == "买入",
        f"建议: {weighted.final_suggestion}, 置信度: {weighted.confidence}")

    majority = aggregate_majority(opinions)
    log("多数投票", majority.positive_count >= 2,
        f"{majority.positive_count}/{majority.total_count} 推荐")

    neutral = [AiOpinion(platform="a", stock_code="600519",
                         suggestion="中性")]
    n_result = aggregate_weighted(neutral)
    log("全部中性时观望", n_result.final_suggestion == "观望",
        f"建议: {n_result.final_suggestion}")


def test_stock_detail_api():
    """测试股票详情API端点（不启动服务器，直接调用handler）"""
    print("\n--- 股票详情API ---")
    from ui.server import APIHandler

    # 检查API是否存在
    log("APIHandler存在", APIHandler is not None)

    methods = [m for m in dir(APIHandler) if m.startswith("_handle_")]
    log("API端点数量", len(methods) >= 6,
        f"已实现: {', '.join(methods)}")


def test_prompt_templates():
    """测试AI提示词模板"""
    print("\n--- 提示词模板 ---")
    from ai.prompt_templates import after_close_prompt, pre_market_prompt

    mock_stock = {"stock_code": "600519", "stock_name": "贵州茅台",
                  "current_price": 188.0, "change_pct": 10.0,
                  "turnover_rate": 5.0, "volume_ratio": 1.5,
                  "continuous_limit_up": 1, "first_limit_up_time": "09:30:00",
                  "circulating_market_value": 2000, "market_cap": 2500}

    prompt = after_close_prompt([mock_stock])
    log("盘后分析模板", "600519" in prompt and "贵州茅台" in prompt,
        f"模板长度: {len(prompt)}字符")

    prompt2 = pre_market_prompt([mock_stock], "美股大涨")
    log("盘前分析模板", "隔夜" in prompt2 and "美股大涨" in prompt2,
        f"含隔夜消息: {'美股大涨' in prompt2}")


def test_technical_score():
    """测试技术评分"""
    print("\n--- 技术评分 ---")
    from ai.technical_analyst import calculate_technical_score

    stock = {"turnover_rate": 5.0, "market_cap": 200,
             "high": 20.0, "low": 18.0, "current_price": 19.5,
             "buy_volume": 100000, "sell_volume": 80000}

    score = calculate_technical_score(stock)
    log("技术评分", score.overall > 0,
        "总分: " + str(score.overall) + "/100")
    log("评分明细条数", len(score.details) >= 3,
        "共 " + str(len(score.details)) + " 项评分")


def test_config_file():
    """测试配置文件读写"""
    print("\n--- 配置文件 ---")
    from ui.server import load_config, save_config

    cfg = load_config()
    log("加载配置", cfg is not None,
        f"含 {len(cfg)} 个顶级配置项")

    screening = cfg.get("screening", {})
    log("筛选配置", "market_cap_min" in screening,
        f"市值下限: {screening.get('market_cap_min')}")


def test_limit_up_cache():
    """测试缓存数据完整性"""
    print("\n--- 缓存数据 ---")
    cache_dir = ROOT / "data" / "history_cache"
    if not cache_dir.exists():
        log("缓存目录", False, "不存在")
        return

    files = list(cache_dir.glob("enriched_*.json"))
    log("缓存文件数量", len(files) > 0, f"{len(files)} 个文件")

    if files:
        latest = files[0]
        data = json.loads(latest.read_text(encoding="utf-8"))
        log("缓存可解析", len(data) > 0, f"{len(data)} 条记录")

        if data:
            s = data[0]
            fields = ["stock_code", "stock_name", "market_cap",
                      "turnover_rate", "current_price"]
            missing = [f for f in fields if f not in s]
            log("关键字段完整性", not missing,
                f"缺失: {missing}" if missing else "完整")


def test_log_files():
    """测试日志文件"""
    print("\n--- 日志文件 ---")
    log_dir = ROOT / "logs"
    if not log_dir.exists():
        log("日志目录", False, "不存在")
        return

    files = sorted(log_dir.glob("*.log"), reverse=True)
    log("日志文件", len(files) > 0, f"{len(files)} 个文件")

    if files:
        size = files[0].stat().st_size
        log("最新日志非空", size > 0, f"{size} 字节")


if __name__ == "__main__":
    print("=" * 60)
    print("  AI 量化交易系统 — 模块测试")
    print("  " + time.strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 60)

    tests = [
        ("事件总线", test_event_bus),
        ("状态机", test_state_machine),
        ("五维筛选", test_screening),
        ("同花顺解析", test_data_fetcher_thsz),
        ("数据合并", test_merge_thsz_mootdx),
        ("AI意见聚合", test_ai_opinion_aggregation),
        ("股票详情API", test_stock_detail_api),
        ("提示词模板", test_prompt_templates),
        ("技术评分", test_technical_score),
        ("配置文件", test_config_file),
        ("缓存数据", test_limit_up_cache),
        ("日志文件", test_log_files),
    ]

    passed = 0
    failed = 0
    for name, fn in tests:
        try:
            fn()
            passed += 1
        except Exception as e:
            print(f"\n--- {name} ---")
            print(f"  [FAIL] 异常: {e}")
            failed += 1

    print(f"\n{'='*60}")
    print(f"  总览: {passed}/{passed+failed} 通过")
    if failed:
        print(f"  {failed} 个模块异常，需排查")
    print(f"{'='*60}")