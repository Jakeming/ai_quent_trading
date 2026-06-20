# tests/test_fetcher.py 需要添加：
from data.adapters.base_adapter import fetch_limit_up_list

def test_fetch_today():
   data = fetch_limit_up_list()
   assert len(data) > 0
   print(f"成功获取 {len(data)} 条涨停数据")
