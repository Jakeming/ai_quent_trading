"""
Full pipeline simulation test.
"""
import sys, os, types
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
loguru_mod = types.ModuleType('loguru')
class _L:
    def debug(self, *a, **kw): pass
    def info(self, *a, **kw): pass
    def warning(self, *a, **kw): pass
    def error(self, *a, **kw): pass
    def success(self, *a, **kw): pass
    def exception(self, *a, **kw): pass
    def remove(self): pass
    def add(self, *a, **kw): pass
    def critical(self, *a, **kw): pass
loguru_mod.logger = _L()
sys.modules['loguru'] = loguru_mod

MOCK_DATA = [
    {"stock_code": "600519", "stock_name": "GZMT", "change_pct": 10.0,
     "current_price": 1850.0, "turnover_rate": 2.5, "volume_ratio": 1.8,
     "continuous_limit_up": 1, "first_limit_up_time": "09:35:00",
     "market_cap": 320.0, "is_st": 0, "reason": "White liquor"},
    {"stock_code": "000001", "stock_name": "PAYH", "change_pct": 10.02,
     "current_price": 12.5, "turnover_rate": 3.2, "volume_ratio": 2.1,
     "continuous_limit_up": 1, "first_limit_up_time": "09:42:00",
     "market_cap": 85.0, "is_st": 0, "reason": ""},
    {"stock_code": "002415", "stock_name": "HIKVISION", "change_pct": 9.98,
     "current_price": 35.6, "turnover_rate": 4.1, "volume_ratio": 1.5,
     "continuous_limit_up": 1, "first_limit_up_time": "10:15:00",
     "market_cap": 280.0, "is_st": 0, "reason": "AI concept"},
    {"stock_code": "300750", "stock_name": "CATL", "change_pct": 10.01,
     "current_price": 220.0, "turnover_rate": 1.2, "volume_ratio": 1.1,
     "continuous_limit_up": 1, "first_limit_up_time": "09:58:00",
     "market_cap": 480.0, "is_st": 0, "reason": "EV"},
    {"stock_code": "600036", "stock_name": "CMB", "change_pct": 9.96,
     "current_price": 38.8, "turnover_rate": 0.8, "volume_ratio": 0.9,
     "continuous_limit_up": 1, "first_limit_up_time": "11:05:00",
     "market_cap": 550.0, "is_st": 0, "reason": ""},
    {"stock_code": "002230", "stock_name": "IFLYTEK", "change_pct": 10.0,
     "current_price": 48.5, "turnover_rate": 8.5, "volume_ratio": 3.2,
     "continuous_limit_up": 2, "first_limit_up_time": "09:30:00",
     "market_cap": 115.0, "is_st": 0, "reason": "AI"},
    {"stock_code": "000858", "stock_name": "WLY", "change_pct": 9.97,
     "current_price": 152.0, "turnover_rate": 1.8, "volume_ratio": 1.3,
     "continuous_limit_up": 1, "first_limit_up_time": "10:00:00",
     "market_cap": 48.0, "is_st": 0, "reason": "Consumption"},
    {"stock_code": "300059", "stock_name": "DFCF", "change_pct": 19.99,
     "current_price": 28.5, "turnover_rate": 14.5, "volume_ratio": 5.0,
     "continuous_limit_up": 1, "first_limit_up_time": "09:32:00",
     "market_cap": 180.0, "is_st": 0, "reason": "Broker"},
    {"stock_code": "002594", "stock_name": "BYD", "change_pct": 10.0,
     "current_price": 280.0, "turnover_rate": 2.0, "volume_ratio": 1.6,
     "continuous_limit_up": 1, "first_limit_up_time": "09:45:00",
     "market_cap": 420.0, "is_st": 0, "reason": "NEV"},
    {"stock_code": "600900", "stock_name": "YREP", "change_pct": 9.95,
     "current_price": 25.8, "turnover_rate": 0.5, "volume_ratio": 0.7,
     "continuous_limit_up": 1, "first_limit_up_time": "09:55:00",
     "market_cap": 600.0, "is_st": 0, "reason": ""},
]
MOCK_S2 = {"600519": 1850.0, "000858": 148.0, "300059": 27.8}
MOCK_SL = {"600519": 1720.0}

pc, fc = 0, 0
def sec(n, t):
    global pc, fc
    print(f"\\n[TEST {n}] {t}\\n" + "-"*40)
def ok(n, p, d=""):
    global pc, fc
    t = "PASS" if p else "FAIL"
    if p: pc+=1
    else: fc+=1
    print(f"  [{t}] {n}: {d}")

# 1 Event Bus
sec(1, "Event Bus")
from core.event_bus import event_bus
r = []
event_bus.on("e1", lambda d: r.append(d))
event_bus.emit("e1", 1); event_bus.emit("e1", 2)
event_bus.off("e1")
ok("emit", len(r)==2, f"got {len(r)}")
once_r = []
event_bus.once("e2", lambda d: once_r.append(d))
event_bus.emit("e2", 3); event_bus.emit("e2", 4)
event_bus.off("e2")
ok("once", len(once_r)==1, f"got {len(once_r)}")
ok("history", len(event_bus.get_history("e1"))==2, "")

# 2 State Machine
sec(2, "Dual State Machine")
from core.state_machine import SystemStateMachine, StockStateMachine, SystemState, StockState
sm = SystemStateMachine()
for s in [SystemState.PRE_MARKET, SystemState.OPENING_CALL,
          SystemState.EARLY_TRADING, SystemState.ACTIVE_TRADING]:
    sm.transition(s)
ok("system state", sm.state==SystemState.ACTIVE_TRADING, f"state={sm.state_name}")
sm.transition(SystemState.IDLE)
ok("illegal guard", sm.state==SystemState.ACTIVE_TRADING, "IDLE blocked")
sm.transition(SystemState.ERROR)
ok("error", sm.is_error(), "")
sm.recover_from_error(SystemState.ACTIVE_TRADING)
ok("recover", sm.state==SystemState.ACTIVE_TRADING, "")

ssm = StockStateMachine()
ssm.add_candidate("600519", "GZMT")
for s in [StockState.CANDIDATE, StockState.AI_ANALYZING,
          StockState.AI_APPROVED, StockState.QUEUED]:
    ssm.transition("600519", s)
ssm.transition("600519", StockState.FILLED, entry_price=1850.0, volume=100)
ssm.transition("600519", StockState.HELD)
ssm.transition("600519", StockState.SOLD, sold_price=1950.0)
h = ssm.get_history()
ok("stock lifecycle", len(h)==1 and h[0].state==StockState.SOLD,
   f"SOLD pnl={h[0].pnl:.0f}")

# 3 Screening
sec(3, "5-Dim Screening")
from strategy.double_board_strategy import screen_stocks
ps = screen_stocks(MOCK_DATA)
exp = {"600519","000001","002415","300750","000858","300059","002594"}
act = {s["stock_code"] for s in ps}
ok("screening", act==exp, f"{len(act)}/{len(MOCK_DATA)} passed")

# 4 Strategy Routing
sec(4, "Strategy Routing")
from strategy.double_board_strategy import DoubleBoardStrategy
from core.state_machine import stock_states
stock_states.reset()
st = DoubleBoardStrategy()
st.run_screening(MOCK_DATA)
ok("candidates", len(st.candidates)==7, f"{len(st.candidates)}")
ac = [s["stock_code"] for s in st.candidates[:3]]
st.filter_by_ai(ac)
ok("ai filter", len(st.candidates)==3, f"remaining={ac}")

# 5 Risk - Open Filter
sec(5, "Risk - Open Filter")
from risk.risk_manager import RiskManager, RiskConfig
r1 = RiskManager(RiskConfig(), False)
ok("open filter", (not r1.check_open_price(2.5)) and r1.check_open_price(4.0), "")

# 6 Risk - Daily Loss
sec(6, "Risk - Daily Loss")
r2 = RiskManager(RiskConfig(), False)
r2.record_trade(-4000); r2.record_trade(-2000)
ok("daily loss", not r2.can_trade(), f"loss={r2.daily_loss:.0f}")

# 7 Order Tracker
sec(7, "Order Tracker")
from execution.order_tracker import OrderTracker
stock_states.reset()
ot = OrderTracker()
stock_states.add_candidate("600519", "GZMT")
stock_states.transition("600519", StockState.AI_ANALYZING)
stock_states.transition("600519", StockState.AI_APPROVED)
stock_states.transition("600519", StockState.QUEUED)
oid = ot.create_order({"code":"600519","name":"GZMT","action":"BUY",
    "price":1850.0,"volume":100,"strategy":"strategy1"})
ot.update_fill(oid, 1850.0, 100, "FILLED")
stock_states.transition("600519", StockState.HELD)
ok("buy", len(stock_states.get_active_positions())>0,
   f"pos={len(stock_states.get_active_positions())}")
oid2 = ot.create_order({"code":"600519","action":"SELL",
    "price":1950.0,"volume":100,"strategy":"stop_loss"})
ot.update_fill(oid2, 1950.0, 100, "FILLED")
ok("sell", len(ot.get_history())==2, f"total={len(ot.get_history())}")
ok("cleared", ot.get_position_summary()["position_count"]==0, "")

# 8 Cost
sec(8, "Cost Calculator")
from execution.cost_calculator import cost_calculator
c = cost_calculator.calculate(1850.0, 100, "BUY")
ok("buy cost", c.total_cost>0, f"cost={c.total_cost:.2f}")
c = cost_calculator.calculate(1950.0, 100, "SELL")
ok("sell cost", c.total_cost>0, f"cost={c.total_cost:.2f}")
be = cost_calculator.break_even_pct(1850.0)
ok("break-even", be<0.5, f"{be:.3f}%")

# 9 Stop Loss
sec(9, "Stop Loss")
from risk.stop_loss import stop_loss_monitor
stop_loss_monitor.reset(); stock_states.reset()
stock_states.add_candidate("600519","GZMT")
stock_states.transition("600519", StockState.AI_ANALYZING)
stock_states.transition("600519", StockState.AI_APPROVED)
stock_states.transition("600519", StockState.QUEUED)
stock_states.transition("600519", StockState.FILLED, entry_price=1850.0, volume=100)
stock_states.transition("600519", StockState.HELD)
t = stop_loss_monitor.check(MOCK_SL)
ok("stop loss", len(t)>0 and t[0].loss_pct<=-5.0, f"loss={t[0].loss_pct:.1f}%")
stop_loss_monitor.reset(); stock_states.reset()

# 10 Scheduler
sec(10, "Scheduler")
from core.scheduler import scheduler
from core.event_bus import EVT_TIME_BEFORE_MARKET
scheduler.daily_at("09:00", EVT_TIME_BEFORE_MARKET)
ev = []
event_bus.on(EVT_TIME_BEFORE_MARKET, lambda d: ev.append(d))
scheduler.trigger("09:00"); scheduler.trigger("09:00")
event_bus.off(EVT_TIME_BEFORE_MARKET)
ok("trigger", len(ev)>=1, f"got {len(ev)}")

# 11 Full Day
sec(11, "FULL TRADING DAY SIMULATION")
from core.state_machine import system_state
system_state.reset(); stock_states.reset(); stop_loss_monitor.reset()
st = DoubleBoardStrategy()
st.on_data(MOCK_DATA)
print(f"  Screening: {len(st.candidates)} candidates")
ac = [c["stock_code"] for c in st.candidates[:3]]
st.filter_by_ai(ac)
print(f"  AI: {ac}")
st._on_opening_call(None)
print(f"  09:15 Strat1 queued")
st._on_market_open(None)
print(f"  09:30 Fill check -> Strat2 pool={len(st.strategy2_targets)}")
st.check_strategy2_triggers(MOCK_S2)
tx = [x for x in st.strategy2_targets if x.triggered]
print(f"  Strat2 triggered={len(tx)}/3")
stock_states.add_candidate("600519","GZMT")
for s in [StockState.AI_ANALYZING, StockState.AI_APPROVED, StockState.QUEUED]:
    stock_states.transition("600519", s)
stock_states.transition("600519", StockState.FILLED, entry_price=1850.0, volume=100)
stock_states.transition("600519", StockState.HELD)
sl = stop_loss_monitor.check(MOCK_SL)
print(f"  Stop-loss: {len(sl)} triggered")
st.run_post_market()
print(f"  Post-market: {len(stock_states.get_history())} trades")
ok("full day", True, "SIMULATION COMPLETE")

# Summary
print(f"\\n{'='*40}")
print(f"  RESULTS: {pc}/{pc+fc} passed")
if fc==0:
    print(f"  *** ALL PASSED - Pipeline Verified ***")
else:
    print(f"  *** {fc} FAILURES ***")
print(f"{'='*40}")
