"""AI 决策聚合逻辑测试 — 验证三种聚合策略"""
import sys, os, types
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

loguru = types.ModuleType('loguru')
class _L:
    def debug(self, *a, **kw): pass
    def info(self, *a, **kw): pass
    def warning(self, *a, **kw): pass
    def error(self, *a, **kw): pass
    def success(self, *a, **kw): pass
    def critical(self, *a, **kw): pass
    def remove(self): pass
    def add(self, *a, **kw): pass
loguru.logger = _L()
sys.modules['loguru'] = loguru

from ai.decision_maker import (
    AiOpinion, AggregatedDecision,
    aggregate_weighted, aggregate_majority, aggregate_meta,
    aggregate_by_stock, parse_json_from_response,
)

pc, fc = 0, 0
def ok(name, passed, detail=""):
    global pc, fc
    tag = "PASS" if passed else "FAIL"
    if passed: pc+=1
    else: fc+=1
    print(f"  [{tag}] {name}: {detail}")

# ====== Test 1: Parse JSON ======
print("\n[TEST 1] Parse JSON from response")
t1 = '{"candidates": [{"stock_code": "600519", "suggestion": "强烈推荐", "overall_score": 90}]}'
r1 = parse_json_from_response(t1)
ok("direct json", r1 is not None and r1["candidates"][0]["stock_code"] == "600519", "")

t2 = 'Some text\n```json\n{"candidates": [{"stock_code": "000001", "suggestion": "推荐"}]\n}\n```'
r2 = parse_json_from_response(t2)
ok("code block json", r2 is not None and r2["candidates"][0]["stock_code"] == "000001", "")

t3 = "随意文本，没有 JSON"
r3 = parse_json_from_response(t3)
ok("no json", r3 is None, "")

# ====== Test 2: Weighted Aggregation ======
print("\n[TEST 2] Weighted Aggregation")
ops = [
    AiOpinion("deepseek", "600519", "强烈推荐", 100, "龙头"),
    AiOpinion("kimi", "600519", "推荐", 75, "看好"),
    AiOpinion("tongyi", "600519", "中性", 50, "观望"),
    AiOpinion("yiyan", "600519", "不推荐", 25, "风险高"),
    AiOpinion("doubao", "600519", "推荐", 75, "可参与"),
]
dec = aggregate_weighted(ops)
ok("weighted result", dec.final_suggestion == "买入", f"score={dec.avg_score}, suggestion={dec.final_suggestion}")
ok("weighted positive", dec.positive_count == 3, f"{dec.positive_count}/5 positive")
ok("weighted method", dec.method_used == "weighted", "")

# ====== Test 3: Majority Voting ======
print("\n[TEST 3] Majority Voting")
dec2 = aggregate_majority(ops)
ok("majority result", dec2.final_suggestion == "买入",
   f"{dec2.positive_count}/{dec2.total_count} positive -> {dec2.final_suggestion}")

# Test with mostly negative
ops_neg = [
    AiOpinion("deepseek", "600519", "不推荐", 25, ""),
    AiOpinion("kimi", "600519", "不推荐", 25, ""),
    AiOpinion("tongyi", "600519", "中性", 50, ""),
]
dec3 = aggregate_majority(ops_neg, threshold=0.6)
ok("majority negative", dec3.final_suggestion == "不买入", f"{dec3.final_suggestion}")

# ====== Test 4: Meta Judgment ======
print("\n[TEST 4] Meta Judgment (mock)")
mock_judge = lambda prompt: {"final_suggestion": "买入", "confidence": "高", "reason": "综合看好"}
dec4 = aggregate_meta(ops, mock_judge)
ok("meta result", dec4.final_suggestion == "买入", f"{dec4.final_suggestion}")

# ====== Test 5: Grouped By Stock ======
print("\n[TEST 5] Grouped By Stock")
all_ops = ops + [
    AiOpinion("deepseek", "000001", "推荐", 75, ""),
    AiOpinion("kimi", "000001", "中性", 50, ""),
]
grouped = aggregate_by_stock(all_ops, method="weighted")
ok("grouped count", len(grouped) == 2, f"stocks: {list(grouped.keys())}")
ok("600519 decision", grouped["600519"].final_suggestion == "买入", "")
ok("000001 decision", grouped["000001"].final_suggestion == "观望", "")

# ====== Summary ======
print(f"\n{'='*40}")
print(f"  RESULTS: {pc}/{pc+fc} passed")
if fc == 0:
    print("  *** ALL PASSED ***")
else:
    print(f"  *** {fc} FAILURES ***")
print(f"{'='*40}")
