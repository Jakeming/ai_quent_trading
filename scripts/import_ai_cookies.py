"""
导入 AI 平台 Cookie（从浏览器复制到 Chrome profile）
运行: python scripts/import_ai_cookies.py
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

ROOT = Path(__file__).parent.parent
PROFILES_DIR = ROOT / "data" / "browser_profile"

COOKIE_DATA = {
    "deepseek": {
        "domain": "chat.deepseek.com",
        "cookies": "smidV2=20260305215430f6da6d66e7f44650eb3bb53307fee3e400d6f2ead41ddbfd0; .thumbcache_6b2e5483f9d858d7c661c5e276b6a6ae=QJLi51GN/FA7MktjIArShxKPYaYyFImZjt59quO4YxC+2bAztXxCzdhG1ohljrailJRTUzboEIo2AxomtcWs2A%3D%3D; HWWAFSESTIME=1781661733631; HWWAFSESID=a719516216d4cda7c47e; ds_session_id=e2fa467f5b3e4cdf8a218c6e7de6acd0",
    },
    "kimi": {
        "domain": "kimi.moonshot.cn",
        "cookies": "theme=light; __snaker__id=fLqXhtOYnDJAT8A6; kimi-auth=eyJhbGciOiJIUzUxMiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJ1c2VyLWNlbnRlciIsImV4cCI6MTc4NDE4MzA0NiwiaWF0IjoxNzgxNTkxMDQ2LCJqdGkiOiJkOG9lbzFnZzk1Z2w2cDA0cnZ2ZyIsInR5cCI6ImFjY2VzcyIsImFwcF9pZCI6ImtpbWkiLCJzdWIiOiJjcmUxZm8xcmRpamVhbnQ2dTFqZyIsInNwYWNlX2lkIjoiY3JlMWZvMXJkaWplYW50NnUxajAiLCJhYnN0cmFjdF91c2VyX2lkIjoiY3JlMWZvMXJkaWplYW50NnUxaWciLCJzc2lkIjoiMTczMDUzNDU0NTA5NjkzNjU0OSIsImRldmljZV9pZCI6Ijc2MjMyMzk3MTY4NDE3NzYxNDAiLCJyZWdpb24iOiJjbiIsIm1lbWJlcnNoaXAiOnsibGV2ZWwiOjEwfX0.itMuXhNchrAdBfqRPXtcVL2N2kNG9cXVq8fcPMlyjzHCSOK7BQwwEBc3kPsu9OeafQXNE3Bx8aKMKByyzOW1Ug; Hm_lvt_358cae4815e85d48f7e8ab7f3680a74b=1781591047,1781700649; Hm_lpvt_358cae4815e85d48f7e8ab7f3680a74b=1781700649; HMACCOUNT=0013258A22BB9E67",
    },
    "tongyi": {
        "domain": "tongyi.aliyun.com",
        "cookies": "UM_distinctid=19d3296c274afa-021d2ce72807fe-26061f51-1bcab9-19d3296c2752775; cna=mT9OIhB1MA4CAXtY5CEFXuVx; tongyi_sso_ticket=nJIe_3x9ltP7qlS_rAHMkfk8AIFYLStreMU*Ent6AHvLFvsFhJ_IsAlbf7VJcD3C0; tongyi_sso_ticket_hash=tytk_hash:e205a0edb3db8d6125d8666a88a779cc; _ON_EXT_DVIDN=eCy#AANrtqS5vmwyRc7iWiJi5mXMURcERPsBfxRB/MFL1oFuL2lsIpu3zWU3flxrXNYLTfw=; _qk_bx_ck_v1=eyJkZXZpY2VJZCI6ImVDeSNBQU5ydHFTNXZtd3lSYzdpV2lKaTVtWE1VUmNFUlBzQmZ4UkIvTUZMMW9GdUwybHNJcHUzeldVM2ZseHJYTllMVGZ3PSIsImRldmljZUZpbmdlcnByaW50IjoiN2JhZDQzOGRmZWFiYTAyYzI5ZjNmZGNkYmZmMmE3YTUifQ==; _er_uuid=BHHEGHFEBADJG-GJPSp3WxoF; _er_is_back_to_node=1; theme-mode=light; _qw_bx_timeout_v1=1000; XSRF-TOKEN=b5576236-fbbe-41cc-a4be-e5a3e868fb52; xlly_s=1; _qk_bx_um_v1=eyJ1ZCI6IlQyZ0EzOWx4TjZPeDJ5RzVyV1JJenRjaEtIMUVNRHZhdUZnT2tBbkV4aDBQSU9INU0zNTdoVC1uVThoUGc5NWgxODg9IiwiZXAiOjE3ODE3MjA0MDg0ODh9; isg=BIqKY60n1PeoZ1uuFajT9tvY23Asew7VUZWdchSJ91xKxwGCnwmk5sUh1TMbMoZt; tfstk=giSKJpT7-5VHg2E_MD4GrmVo2GegpPXFf6WjqQAnP1COhtlHPebH2aBfMUY7THjR6_1QL0xBNFM1i_nSVegCC3CDh0snRzuJyL5lrpNUTLK6eLv5qWSR70BVUM2eqJ-FL3-7iSqm29We4ixciXFGC89y2pgjnpmCL3-7sAm7ooBF9LcAwBt7Bh92ebtWRU6s5CJoRQ1WOFG6HK-WN_1WfV9XHp9IV2MsfCJWVQ1WVRK6_LxWN_t7BOGYj8AszQiR7yaIRSuO10i5XpLQS9OsVdS9pedfdGiSVYJpJI6B1WCM57Y1UUIrU0LfdZ5yh6GQwQSOCM_fG50HOZpRnaBQActhY9_XPiNrPsKdwEsBWYifL3dJXdsbEqRGXBf5vFwmDUx1mEtCSPPHrHpANM5Ke01fItje7gFx1Q7H3h9R4-gJwUsrDijYf2hDML0QBR3rze9N1GNu9ivCY6J9iJUoz48gldd0BR3rze9wBI2GD4uySr1..",
    },
    "yiyan": {
        "domain": "yiyan.baidu.com",
        "cookies": "BIDUPSID=6C2E515DCC90362E1B3799ADC8DC7136; PSTM=1755015382; BAIDUID=772A7C1EF1A064DE40B04BA1551065E7:FG=1; BDUSS=o0RTI3T1JDZS1mN00yb3hVWnNhOVo4Z2JlY0xlRUZYZXQ0Q3Rwa2I4Z2xCTTFvSVFBQUFBJCQAAAAAAAAAAAEAAABl2f3H0~a1vcTjzuHO3rvaAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACV3pWgld6VoN1; BDUSS_BFESS=o0RTI3T1JDZS1mN00yb3hVWnNhOVo4Z2JlY0xlRUZYZXQ0Q3Rwa2I4Z2xCTTFvSVFBQUFBJCQAAAAAAAAAAAEAAABl2f3H0~a1vcTjzuHO3rvaAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACV3pWgld6VoN1; MAWEBCUID=web_NILxwtfJbnmINeAwdDDaETcJVAoctjTzfTInvQvAIcxFPjXWDP; MCITY=-303%3A; H_WISE_SIDS_BFESS=63142_67861_68166_69007_69176_69194_69242_69229_69241_69236_69294_69373_69418_69416_69441_69429_69449_69588_69648_69675_69720_69783_69800_69808_69836_69841_69924_69896_69961_70012_70030_70047_70022_70087_70038_70054_70057_70101_70147_70127_70180_70162_70221_70263_70189_70240_70212_70269_68736_70322; BAIDUID_BFESS=772A7C1EF1A064DE40B04BA1551065E7:FG=1; ZFY=vLcs8wY7JHjTdeMRWB66OdRQHUd9phIYbWIBx502Hww:C; BA_HECTOR=20210g8481008h84242k800g018h241l3561128; H_WISE_SIDS=63142_67861_68166_69007_69294_70101_70806_70549_70848_70907_70916_70940_70970_71036_71050_71053_71062_71080_71096_71106_71139; BDRCVFR[feWj1Vr5u3D]=I67x6TjHwwYf0; PSINO=7; delPer=0; BDORZ=B490B5EBF6F3CD402E515D22BCDA1598; H_PS_PSSID=63142_67861_68166_69007_69294_70101_70806_70549_70848_70907_70916_70940_70970_71036_71050_71053_71062_71080_71096_71106_71139; RT=\"z=1&dm=baidu.com&si=a256a9aa-3b79-4ea2-ae92-122de29c9515&ss=mqi2oiv4&sl=0&tt=0&bcn=https%3A%2F%2Ffclog.baidu.com%2Flog%2Fweirwood%3Ftype%3Dperf\"; __bid_n=19ecf1a97139216c5d2c68; ab_sr=1.0.1_NjQyYzBjOGY4NTZlNmE2NDI2NzBjNjQ5OTdhNWE3OWQwNmM1ODMzNTFjNzQzY2FmOTEyNjQ0MTBhZTdjYzUyNjljOTgwYWFjZDQwYjQwMjEwYzY3MDY5ODY4MTY4YzQ2YzA4MmQwZDYzNTE1ZGZhM2U2ZmVlNzEwMWNlMDk4NmQ2OGQxNWYxOGVjN2VmZDM5YTE0OTFlYmE0Yjg2ZmZmMzM1OTMyNGFjYTE3N2FiNjk2NjNhZmE5ZjcyYzFmOGRj; XFS=QeoSuWQWF0OpMf7jR%2Faf3xl5NxKlaGRihiVblXUlTjE%3D",
    },
    "doubao": {
        "domain": "www.doubao.com",
        "cookies": "_ga=GA1.1.43982229.1754668108; _ga_G8EP5CG8VZ=GS2.1.s1754668108$o1$g1$t1754668138$j30$l0$h0; passport_csrf_token=5bd3b72ddacfb936d4e02b305c6148dc; passport_csrf_token_default=5bd3b72ddacfb936d4e02b305c6148dc; passport_mfa_token=CjelP3QxleqHiDi%2B3UAF%2FlVZm6hssNIq88FNLIoLQ5jh4mklPf6pBqA9NdSegINpVN6P9MnUpg6PGkoKPAAAAAAAAAAAAABQc2HyfBt%2FCqRbJtkpvxyrlXLZ%2Bjg9ZlZHI9I1%2F2GpWS6A0k8jcovINHRbe%2B%2BEwwteUhCCjpIOGPax0WwgAiIBA7ILaNs%3D; d_ticket=5398d308da090921ad002b79e36fde1938312; multi_sids=534812700449034%3A2b3aff5619967a2b9a42f16a35205b5a; odin_tt=35f45a71b40ad697174df6367f7a941dd18f5ea59a796b0c1c4bca4392695dba15d2b0db9b3d914751fe3f8835d73fe6aae74c026692d1a8dc4bef752ecc1e87; n_mh=tgocWzywdGeWyern_sGTNVfF44hVfVM6hfOn_Z_grTw; passport_auth_status=1a4eb01aa64e97e4def030c5464551ee%2C; passport_auth_status_ss=1a4eb01aa64e97e4def030c5464551ee%2C; uid_tt=02c396b0fc532ee02f20988052c5ccc9; uid_tt_ss=02c396b0fc532ee02f20988052c5ccc9; sid_tt=2b3aff5619967a2b9a42f16a35205b5a; sessionid=2b3aff5619967a2b9a42f16a35205b5a; sessionid_ss=2b3aff5619967a2b9a42f16a35205b5a; is_staff_user=false; has_biz_token=false; x-tt-multi-sids=U19bTxxFUlIdWVVKWx5XV0oxRg0eCgMfU1peThRBUgMfD1gSXx8FQ08RR1ofW1AbUw0=; flow_cur_user_sec_id=Kz9bAGEdJCBsLCAyRnQJPBQRQiZLDj81DisqD0YuNix6DwYVCR4SRj46TSt+MVUsLj4qDURDEg==; flow_multi_user_sec_info=Kz9bAGEdJCBsLCAyRnQJPBQRQiZLDj81DisqD0YuNix6DwYVCR4SRj46TSt+MVUsLj4qDURDElgXXFZEUhlRS0FDRV8bWw==; __tea__ug__uid=5527661779618209621; bd_sso_hi3jfd=cGXhPxGxjn0CZFU6EP3P%2BgjFSmLufS4Q0iIfXA%3D%3D; locale=; user_token=qyrnAKsQ4brIDAGghFKOQa11IhjjsJ9bWRIydlh7mVU9q4Kkb0EiQTF8jdrPkgOvZ6ACQtavD2cVnAGqcx5vtgFcy%2FspD3FDvFNJFUEB7QvnX6j9VqRm%2BHRvDzY%3D; s_v_web_id=verify_mpgiivl0_uzYAC4I6_3jFl_4uA0_8fdl_0LbsupZv8yg6; sid_guard=2b3aff5619967a2b9a42f16a35205b5a%7C1781577439%7C2592000%7CThu%2C+16-Jul-2026+02%3A37%3A19+GMT; session_tlb_tag=sttt%7C6%7CKzr_VhmWeiuaQvFqNSBbWv_________vFlk7-YwKUyThKFHxkcFabK1QwO6RQ3yLs2_fwMg_ZTw%3D; sid_ucp_v1=1.0.0-KDVkMGY4ZTUyZDI1MTdlMDM3NDA5OGQwNDVmZDgwOGY2OTBhMTNjMjYKHwiKsqDIjM15EN_twtEGGMKxHiAMMJGjsrQGOAJA8QcaAmxxIiAyYjNhZmY1NjE5OTY3YTJiOWE0MmYxNmEzNTIwNWI1YQ; ssid_ucp_v1=1.0.0-KDVkMGY4ZTUyZDI1MTdlMDM3NDA5OGQwNDVmZDgwOGY2OTBhMTNjMjYKHwiKsqDIjM15EN_twtEGGMKxHiAMMJGjsrQGOAJA8QcaAmxxIiAyYjNhZmY1NjE5OTY3YTJiOWE0MmYxNmEzNTIwNWI1YQ; biz_trace_id=f910cc0e; ttwid=1%7CF4oyrn6SJfQNGu6J-yX2a9PwoCHvs18MJAK9HD14WOM%7C1781700873%7Cc629b5b90a514742f2721d792cd3f61b417caf803971c7de2a2b088ce68dcb9f",
    },
}


def import_cookies(platform_name, domain, cookie_str):
    profile_path = str(PROFILES_DIR / platform_name)
    opts = Options()
    opts.add_argument(f"--user-data-dir={profile_path}")
    opts.add_argument("--start-maximized")
    driver = webdriver.Chrome(options=opts)
    try:
        driver.get(f"https://{domain}")
        time.sleep(2)
        for item in cookie_str.split(";"):
            item = item.strip()
            if not item or "=" not in item:
                continue
            key, value = item.split("=", 1)
            try:
                driver.add_cookie({"name": key.strip(), "value": value.strip(), "domain": domain, "path": "/"})
            except:
                pass
        driver.get(f"https://{domain}")
        time.sleep(2)
        print(f"  OK {platform_name}")
        return True
    except Exception as e:
        print(f"  FAIL {platform_name}: {e}")
        return False
    finally:
        driver.quit()


def main():
    print("Importing AI platform cookies...")
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    ok = 0
    for name, data in COOKIE_DATA.items():
        if data["cookies"]:
            print(f"  [{name}] {data['domain']}...")
            if import_cookies(name, data["domain"], data["cookies"]):
                ok += 1
    print(f"Done: {ok}/{len([d for d in COOKIE_DATA.values() if d['cookies']])}")


if __name__ == "__main__":
    main()
