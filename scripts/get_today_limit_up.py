"""
获取今日沪深A股涨停榜数据
使用稳定数据源
"""
import sys
sys.path.insert(0, 'E:/ProgramData/ai_quant_trading')

from data.adapters.stable_sources import fetch_limit_up_stable
from datetime import datetime


def print_limit_up_board():
    """打印涨停榜"""
    print("\n" + "="*80)
    print(f"今日沪深A股涨停榜 - {datetime.now().strftime('%Y-%m-%d')}")
    print("="*80)
    
    try:
        # 获取涨停数据
        data = fetch_limit_up_stable(source='auto')
        
        if not data:
            print("\n[!] 今日无涨停股票（可能非交易日或数据源暂时不可用）")
            return
        
        print(f"\n[OK] 共获取 {len(data)} 只涨停股票\n")
        
        # 按连续涨停天数排序
        data.sort(key=lambda x: x.get('continuous_limit_up', 1), reverse=True)
        
        # 打印表头
        print(f"{'序号':<6} {'代码':<10} {'名称':<12} {'涨跌幅':<10} {'换手率':<10} {'连板':<8} {'封板资金(万)':<12}")
        print("-" * 80)
        
        # 打印每只股票
        for i, stock in enumerate(data, 1):
            code = stock['stock_code']
            name = stock['stock_name']
            change_pct = stock.get('change_pct', 0)
            turnover_rate = stock.get('turnover_rate', 0)
            continuous = stock.get('continuous_limit_up', 1)
            limit_amount = stock.get('limit_amount', 0)
            
            # 连板标记
            board_mark = ""
            if continuous >= 5:
                board_mark = "[HOT]"
            elif continuous >= 3:
                board_mark = "[STAR]"
            elif continuous == 2:
                board_mark = "[NEW]"
            
            print(f"{i:<6} {code:<10} {name:<12} {change_pct:>8.2f}% {turnover_rate:>8.2f}% {continuous:>4}天{board_mark:<4} {limit_amount:>12,.0f}")
        
        # 统计信息
        print("\n" + "="*80)
        print("统计分析")
        print("="*80)
        
        # 连板分布
        continuous_stats = {}
        for stock in data:
            c = stock.get('continuous_limit_up', 1)
            continuous_stats[c] = continuous_stats.get(c, 0) + 1
        
        print(f"\n连板分布:")
        for days in sorted(continuous_stats.keys(), reverse=True):
            count = continuous_stats[days]
            bar = "█" * count
            print(f"  {days:2d}连板: {count:2d}只 {bar}")
        
        # 平均换手率
        avg_turnover = sum(s.get('turnover_rate', 0) for s in data) / len(data)
        print(f"\n平均换手率: {avg_turnover:.2f}%")
        
        # 最高连板
        max_continuous = max(s.get('continuous_limit_up', 1) for s in data)
        max_stocks = [s for s in data if s.get('continuous_limit_up', 1) == max_continuous]
        print(f"最高连板: {max_continuous}连板 ({len(max_stocks)}只)")
        for s in max_stocks[:3]:
            print(f"  - {s['stock_code']} {s['stock_name']}")
        
        # 显示涨停原因（如果有）
        reasons = [s.get('reason', '') for s in data if s.get('reason')]
        if reasons:
            print(f"\n热门涨停原因:")
            reason_count = {}
            for r in reasons:
                # 提取关键词
                keywords = r.split('、')[:2]
                for kw in keywords:
                    kw = kw.strip()[:20]
                    if kw:
                        reason_count[kw] = reason_count.get(kw, 0) + 1
            
            # 按出现次数排序
            sorted_reasons = sorted(reason_count.items(), key=lambda x: x[1], reverse=True)
            for reason, count in sorted_reasons[:5]:
                print(f"  - {reason}: {count}只")
        
        print("\n" + "="*80)
        
    except Exception as e:
        print(f"\n[X] 获取失败: {e}")
        print("\n建议:")
        print("1. 检查网络连接")
        print("2. 确认是否为交易日")
        print("3. 查看详细文档: docs/STABLE_DATA_SOURCES.md")


if __name__ == '__main__':
    print_limit_up_board()
