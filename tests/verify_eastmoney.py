import requests

url = "https://push2.eastmoney.com/api/qt/clist/get"
params = {
    "pn": "1", "pz": "5",  # 只取5条测试
    "po": "1", "np": "1",
    "ut": "bd1d9ddb04089700cf9c27f6f7426281",
    "fltt": "2", "invt": "2", "fid": "f3",
    "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23",
    "fields": "f12,f14,f3,f84,f184,f87"
}
headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://quote.eastmoney.com/"}

resp = requests.get(url, params=params, headers=headers)
data = resp.json()
for item in data['data']['diff']:
    print(f"{item['f12']} {item['f14']} 连板{item['f84']} 涨幅{item['f3']}%")