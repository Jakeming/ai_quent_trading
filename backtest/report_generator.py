"""
回测报告生成器 — 输出可读的回测结果

生成：
- 控制台摘要
- Markdown 报告文件
- JSON 数据文件（可供 UI 仪表盘使用）
"""
from typing import List, Dict
from datetime import datetime
from pathlib import Path

from backtest.metrics_calculator import BacktestResult, TradeRecord


class ReportGenerator:
    """回测报告生成器"""

    def __init__(self, output_dir: str = "logs/backtest"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def print_summary(self, result: BacktestResult):
        """打印控制台摘要"""
        print(f"\n{'='*65}")
        print(f"  回测结果摘要")
        print(f"{'='*65}")
        print(f"  初始资金: {result.initial_capital:>10,.2f}")
        print(f"  最终资金: {result.final_capital:>10,.2f}")
        print(f"  总收益:   {result.total_return:>10,.2f} ({result.total_return_pct:+.2f}%)")
        if result.annual_return:
            print(f"  年化收益: {result.annual_return:+.2f}%")
        print(f"  {'─'*50}")

        print(f"  总交易次数: {result.total_trades}")
        print(f"  盈利交易:   {result.winning_trades}")
        print(f"  亏损交易:   {result.losing_trades}")
        print(f"  胜率:       {result.win_rate}%")
        print(f"  平均盈利:   {result.avg_win:>8,.2f}")
        print(f"  平均亏损:   {result.avg_loss:>8,.2f}")
        print(f"  盈亏比:     {result.profit_loss_ratio}")
        print(f"  {'─'*50}")

        print(f"  最大回撤:   {result.max_drawdown:>10,.2f} ({result.max_drawdown_pct:.2f}%)")
        if result.volatility:
            print(f"  年化波动率: {result.volatility:.2f}%")
        if result.sharpe_ratio:
            print(f"  夏普比率:   {result.sharpe_ratio}")
        if result.calmar_ratio:
            print(f"  卡玛比率:   {result.calmar_ratio}")
        print(f"  {'─'*50}")

        print(f"  平均持仓天数: {result.avg_hold_days}")
        print(f"  最长持仓天数: {result.max_hold_days}")
        print(f"{'='*65}")

        if result.strategy_breakdown:
            print(f"\n  策略分类统计:")
            for s, data in result.strategy_breakdown.items():
                print(f"    {s}: {data['count']}笔, 胜率{data['win_rate']}%, 总盈亏{data['total_pnl']:+.2f}")

    def generate_markdown(self, result: BacktestResult, title: str = "回测报告") -> str:
        """生成 Markdown 格式报告

        Args:
            result: 回测结果
            title: 报告标题

        Returns:
            Markdown 文本
        """
        lines = [f"# {title}", ""]
        lines.append(f"> 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")

        lines.append("## 收益概览")
        lines.append("")
        lines.append(f"| 项目 | 值 |")
        lines.append(f"|------|-----|")
        lines.append(f"| 初始资金 | {result.initial_capital:,.2f} |")
        lines.append(f"| 最终资金 | {result.final_capital:,.2f} |")
        lines.append(f"| 总收益 | {result.total_return:+,.2f} ({result.total_return_pct:+.2f}%) |")
        if result.annual_return:
            lines.append(f"| 年化收益 | {result.annual_return:+.2f}% |")
        lines.append("")

        lines.append("## 交易统计")
        lines.append("")
        lines.append(f"| 指标 | 值 |")
        lines.append(f"|------|-----|")
        lines.append(f"| 总交易次数 | {result.total_trades} |")
        lines.append(f"| 盈利 | {result.winning_trades} |")
        lines.append(f"| 亏损 | {result.losing_trades} |")
        lines.append(f"| 胜率 | {result.win_rate}% |")
        lines.append(f"| 平均盈利 | {result.avg_win:,.2f} |")
        lines.append(f"| 平均亏损 | {result.avg_loss:,.2f} |")
        lines.append(f"| 盈亏比 | {result.profit_loss_ratio} |")
        lines.append(f"| 总盈利 | {result.total_profit:,.2f} |")
        lines.append(f"| 总亏损 | {result.total_loss:,.2f} |")
        lines.append("")

        lines.append("## 风险指标")
        lines.append("")
        lines.append(f"| 指标 | 值 |")
        lines.append(f"|------|-----|")
        lines.append(f"| 最大回撤 | {result.max_drawdown:,.2f} ({result.max_drawdown_pct:.2f}%) |")
        if result.volatility:
            lines.append(f"| 年化波动率 | {result.volatility:.2f}% |")
        if result.sharpe_ratio:
            lines.append(f"| 夏普比率 | {result.sharpe_ratio} |")
        if result.calmar_ratio:
            lines.append(f"| 卡玛比率 | {result.calmar_ratio} |")
        lines.append(f"| 平均持仓天数 | {result.avg_hold_days} |")
        lines.append(f"| 最长持仓天数 | {result.max_hold_days} |")
        lines.append("")

        if result.strategy_breakdown:
            lines.append("## 策略分类")
            lines.append("")
            lines.append(f"| 策略 | 交易次数 | 胜率 | 总盈亏 |")
            lines.append(f"|------|----------|------|--------|")
            for s, data in result.strategy_breakdown.items():
                lines.append(f"| {s} | {data['count']} | {data['win_rate']}% | {data['total_pnl']:+,.2f} |")
            lines.append("")

        # 最近 20 笔交易
        if result.trades:
            lines.append("## 最近交易")
            lines.append("")
            lines.append(f"| 代码 | 名称 | 策略 | 入场日 | 出场日 | 入场价 | 出场价 | 盈亏 | 盈亏% |")
            lines.append(f"|------|------|------|--------|--------|--------|--------|------|-------|")
            for t in result.trades[-20:]:
                lines.append(
                    f"| {t.stock_code} | {t.stock_name} | {t.strategy} "
                    f"| {t.entry_date} | {t.exit_date} "
                    f"| {t.entry_price} | {t.exit_price} "
                    f"| {t.pnl:+,.2f} | {t.pnl_pct:+.2f}% |"
                )
            lines.append("")

        # 每日净值
        if result.snapshots:
            lines.append("## 每日净值")
            lines.append("")
            lines.append(f"```")
            for s in result.snapshots:
                lines.append(f"  {s.date}  净值: {s.total_value:>10,.2f}  日盈亏: {s.daily_pnl:>+8,.2f}  累计: {s.cumulative_return:>+6.2f}%")
            lines.append(f"```")

        return "\n".join(lines)

    def save_report(self, result: BacktestResult, filename: str = None) -> str:
        """保存报告到文件

        Args:
            result: 回测结果
            filename: 文件名（默认自动生成）

        Returns:
            文件路径
        """
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"backtest_{timestamp}.md"

        path = self.output_dir / filename

        markdown = self.generate_markdown(result)
        with open(path, "w", encoding="utf-8") as f:
            f.write(markdown)

        print(f"  报告已保存: {path}")
        return str(path)
