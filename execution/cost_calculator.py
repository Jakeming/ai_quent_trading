"""
交易成本计算器

计算 A 股交易费用的全套模型：
- 佣金
- 印花税（仅卖出）
- 过户费
- 滑点成本
"""
from typing import Dict, Optional
from dataclasses import dataclass
from loguru import logger


@dataclass
class CostResult:
    """成本计算结果"""
    gross_amount: float        # 交易总额
    commission: float          # 佣金 = max(成交额 × 万2.5, 最低5元)
    stamp_tax: float           # 印花税 = 成交额 × 0.05%（仅卖出）
    transfer_fee: float        # 过户费 = 成交额 × 万0.1
    slippage: float            # 滑点成本
    total_cost: float          # 总成本
    net_amount: float          # 净金额（买入=支出+成本, 卖出=收入-成本）
    effective_cost_pct: float  # 有效成本比例（总成本/成交额）


class CostCalculator:
    """交易成本计算器

    费率标准（A股）：
    - 佣金：万2.5，最低 5 元
    - 印花税：0.05%（卖出时征收）
    - 过户费：万0.1（双向）
    - 滑点：可配置，默认 0.01%（极端行情可调整）
    """

    def __init__(
        self,
        commission_rate: float = 0.00025,
        min_commission: float = 5.0,
        stamp_tax_rate: float = 0.0005,
        transfer_fee_rate: float = 0.00001,
        slippage_rate: float = 0.0001,
    ):
        self.commission_rate = commission_rate
        self.min_commission = min_commission
        self.stamp_tax_rate = stamp_tax_rate
        self.transfer_fee_rate = transfer_fee_rate
        self.slippage_rate = slippage_rate

    def calculate(
        self,
        price: float,
        volume: int,
        direction: str,
        slippage_pct: float = None,
    ) -> CostResult:
        """计算交易成本

        Args:
            price: 成交价格
            volume: 成交数量
            direction: BUY / SELL
            slippage_pct: 自定义滑点比例（None 使用默认值）

        Returns:
            CostResult
        """
        gross = price * volume
        is_buy = direction.upper() == "BUY"

        # 佣金（双向收取）
        commission = max(gross * self.commission_rate, self.min_commission)

        # 印花税（仅卖出）
        stamp_tax = 0.0
        if not is_buy:
            stamp_tax = gross * self.stamp_tax_rate

        # 过户费（双向）
        transfer_fee = gross * self.transfer_fee_rate

        # 滑点
        slip = slippage_pct if slippage_pct is not None else self.slippage_rate
        slippage = gross * slip

        total = commission + stamp_tax + transfer_fee + slippage

        if is_buy:
            net = gross + total
        else:
            net = gross - total

        return CostResult(
            gross_amount=gross,
            commission=round(commission, 2),
            stamp_tax=round(stamp_tax, 2),
            transfer_fee=round(transfer_fee, 2),
            slippage=round(slippage, 2),
            total_cost=round(total, 2),
            net_amount=round(net, 2),
            effective_cost_pct=round(total / gross * 100, 4) if gross > 0 else 0,
        )

    def break_even_pct(self, buy_price: float) -> float:
        """计算做 T 的保本涨幅

        买入后至少涨多少才能覆盖双向交易成本

        Args:
            buy_price: 买入价格

        Returns:
            保本涨幅百分比
        """
        # 单向成本（买入）
        buy_cost = self.calculate(buy_price, 100, "BUY").total_cost
        # 单向成本（卖出）
        sell_cost = self.calculate(buy_price, 100, "SELL").total_cost
        total = buy_cost + sell_cost
        be_pct = total / (buy_price * 100) * 100
        return round(be_pct, 3)

    def t_profit_zone(self, buy_price: float) -> Dict:
        """计算做 T 不亏区间

        Args:
            buy_price: 买入价格

        Returns:
            { "break_even_pct": 保本涨幅(%),
              "break_even_price": 保本价格,
              "t_sell_min": T 出最低价,
              "t_buy_min": T 入最低价 }
        """
        be_pct = self.break_even_pct(buy_price)
        be_price = round(buy_price * (1 + be_pct / 100), 3)

        return {
            "break_even_pct": be_pct,
            "break_even_price": be_price,
            "t_sell_min": be_price,  # T 出至少需卖到这个价
            "t_buy_min": round(buy_price * (1 - be_pct / 100), 3),  # T 入至少需接回价
        }


# 全局单例（默认费率）
cost_calculator = CostCalculator()
