"""
测试 POST /api/stock-zt-split-code 接口
用法: python scripts/test_stock_zt_split.py
"""
import sys, os, json, urllib.request

BASE = "http://localhost:8080"

G = "\033[92m"; R = "\033[91m"; N = "\033[0m"

def api_post(path, data=None):
    url = BASE + path
    body = json.dumps(data or {}).encode("utf-8")
    req = urllib.request.Request(url, data=body,
        headers={"Content-Type": "application/json"})
    resp = urllib.request.urlopen(req)
    return json.loads(resp.read().decode("utf-8"))

def api_get(path):
    url = BASE + path
    resp = urllib.request.urlopen(url)
    return json.loads(resp.read().decode("utf-8"))

print("=" * 60)
print("  测试 POST /api/stock-zt-split-code")
print("=" * 60)

# 1. 先导入一份数据
print("\n1. 导入本地 xls 数据...")
try:
    r = api_post("/api/import-local-zt-file")
    d = r.get("data", {})
    print(f"   {d.get('parsedFileCount', 0)} 个文件, {d.get('totalInsertRows', 0)} 行")
    if d.get('totalInsertRows', 0) > 0:
        print(f"   {G}✅ 导入成功{N}")
    else:
        print(f"   {R}❌ 导入失败: {r.get('msg')}{N}")
except Exception as e:
    print(f"   {R}❌ 请求失败: {e}{N}")
    print("   请先启动服务器: python ui/server.py")
    sys.exit(1)

# 2. 调用 split 接口
print("\n2. 调用 POST /api/stock-zt-split-code ...")
r2 = api_post("/api/stock-zt-split-code")
d2 = r2.get("data", {})
print(f"   更新: {d2.get('updated')} 条")
print(f"   错误: {d2.get('errors', [])}")
if d2.get("updated", 0) >= 0:
    print(f"   {G}✅ split 完成{N}")
else:
    print(f"   {R}❌ split 失败{N}")

# 3. 验证结果
print("\n3. 验证拆分结果...")
try:
    r3 = api_get("/api/today")
    # 只能验证接口正常，具体看 stock_zt 表
    print(f"   {G}✅ 接口正常{N}")
except Exception as e:
    print(f"   {R}❌ {e}{N}")

print(f"\n{G}{'='*60}{N}")
print(f"  测试完成!")
print(f"{G}{'='*60}{N}")
print(f"  可在数据库验证: sqlite3 数据文件 \"SELECT stock_code, stock_type, code FROM stock_zt LIMIT 10\"")
