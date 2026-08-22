# -*- coding: utf-8 -*-
import os
import sys
import time
import uuid        
import random
import hashlib
import requests
import json
from urllib.parse import urlparse

TARGET_UID = "257999016"
TARGET_SERVER = "cn_gf01"
API_BASE = "https://api-takumi-record.mihoyo.com/game_record/app/genshin/api"
DS2_SALT = "xV8v4Qu54lUKrEYFZkJhB8cuOh9Asafs"
TRANSIENT_HTTP_STATUS = {429, 500, 502, 503, 504}
TRANSIENT_RETCODE = {-1, -100}

def get_cookie_value(cookie: str, key: str) -> str:
    for item in cookie.split(";"):
        kv = item.strip().split("=", 1)
        if len(kv) == 2 and kv[0] == key:
            return kv[1]
    return ""

def generate_ds2(url: str, body: str = "") -> str:
    """
    生成米游社国服 App client_type=5 使用的 DS2。
    GET 请求：body 为空，q 为 URL 中的 query。
    """
    t = int(time.time())
    # DS2 的 r 为 100000~200000 的随机整数。
    # 特殊情况：100000 需要 +542367。
    r = random.randint(100000, 200000)
    if r == 100000:
        r += 542367
    parsed = urlparse(url)
    q = parsed.query
    # DS2:
    # salt={salt}&t={t}&r={r}&b={body}&q={query}
    sign_source = (
        f"salt={DS2_SALT}"
        f"&t={t}"
        f"&r={r}"
        f"&b={body}"
        f"&q={q}"
    )
    c = hashlib.md5(sign_source.encode("utf-8")).hexdigest()
    return f"{t},{r},{c}"

def request_with_retry(request_name, url, headers, attempts=6, base_delay=2):
    last_status = None
    last_error = None
    last_payload = None

    for i in range(attempts):
        retry_index = i + 1
        delay = min(base_delay * (2 ** i), 30)
        try:
            headers["DS"] = generate_ds2(url)
            print(f"[{request_name}] ------------------------------")
            print(f"[{request_name}] 第 {retry_index}/{attempts} 次请求")
            print(f"[{request_name}] 请求 URL: {url}")
            response = requests.get(url, headers=headers, timeout=20)
            last_status = response.status_code
            print(f"[{request_name}] HTTP 状态码: {response.status_code}")
            print(f"[{request_name}] 返回内容: {response.text}")

            payload = None
            retcode = None
            try:
                payload = response.json()
                retcode = payload.get("retcode")
            except ValueError:
                print(f"[{request_name}] 返回内容不是合法 JSON")

            last_payload = payload
            print(f"[{request_name}] 米哈游 retcode: {retcode}")

            if response.status_code == 200 and payload and retcode == 0:
                print(f"[{request_name}] ✅ 请求成功")
                return payload

            retry_reason = None
            if response.status_code in TRANSIENT_HTTP_STATUS:
                retry_reason = f"HTTP {response.status_code}"
            elif retcode in TRANSIENT_RETCODE:
                retry_reason = f"retcode {retcode}"

            if retry_reason and retry_index < attempts:
                print(f"[{request_name}] 可重试异常: {retry_reason}，{delay}s 后重试")
                time.sleep(delay)
                continue

            last_error = retry_reason or f"HTTP {response.status_code}, retcode {retcode}"
            break
        except Exception as e:
            last_error = str(e)
            if retry_index < attempts:
                print(f"[{request_name}] 请求报错，第 {retry_index}/{attempts} 次：{last_error}，{delay}s 后重试")
                time.sleep(delay)
                continue
            break

    print(f"[{request_name}] ❌ 请求最终失败")
    if last_status is not None:
        print(f"[{request_name}] 最终状态码: {last_status}")
    elif last_error:
        print(f"[{request_name}] 最终错误: {last_error}")
    return last_payload

def main():
    cookie = os.environ.get("MIHOYO_COOKIE")
    if not cookie:
        print("❌ 未找到 MIHOYO_COOKIE")
        sys.exit(0)  # 改为0，不阻塞CI

    ltoken = get_cookie_value(cookie, "ltoken")
    ltoken_v2 = get_cookie_value(cookie, "ltoken_v2")
    using_ltoken = ltoken_v2 or ltoken

    print("[调试] Cookie 已传入")
    print(f"[调试] Cookie 长度: {len(cookie)}")
    print(f"[调试] Cookie 包含 ltoken_v2: {'是' if 'ltoken_v2=' in cookie else '否'}")
    print(f"[调试] Cookie 包含 ltoken: {'是' if 'ltoken=' in cookie else '否'}")
    print(f"[调试] 提取到 LToken: {'是' if bool(using_ltoken) else '否'}")

    headers = {
    "Cookie": cookie,
    # 米游社国服 API
    "x-rpc-app_version": "2.71.1",
    "x-rpc-client_type": "5",
    "x-rpc-device_id": str(uuid.uuid4()),
    # 请求验证相关
    "X-Requested-With": "com.mihoyo.hyperion",
    "Origin": "https://api-takumi-record.mihoyo.com",
    "Referer": "https://webstatic.mihoyo.com/",
    "Host": "api-takumi-record.mihoyo.com",
    # 基础请求头
    "Accept": "application/json, text/plain, */*",
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 13; "
        "M2101K9C Build/TKQ1.220829.002; wv) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Version/4.0 Chrome/108.0.5359.128 "
        "Mobile Safari/537.36 miHoYoBBS/2.51.1"
    ),
}
    if using_ltoken:
        headers["x-rpc-ltoken"] = using_ltoken

        test_cookie_auth(cookie, headers)

def test_cookie_auth(cookie, headers):
    print("[auth-test] ==============================")
    print("[auth-test] 测试米哈游账号绑定接口...")
    url = "https://api-takumi.mihoyo.com/binding/api/getUserGameRolesByCookie"
    params = {
        "game_biz": "hk4e_cn"
    }
    try:
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=30
        )
        print("[auth-test] HTTP 状态码:", response.status_code)
        print("[auth-test] 返回内容:", response.text)
        try:
            result = response.json()
            print("[auth-test] retcode:", result.get("retcode"))
            print("[auth-test] message:", result.get("message"))
            if result.get("retcode") == 0:
                print("[auth-test] Cookie 鉴权成功！")
                print("[auth-test] 游戏账号:", result.get("data"))
            else:
                print("[auth-test] Cookie 鉴权失败")
        except Exception as e:
            print("[auth-test] JSON 解析失败:", e)
    except Exception as e:
        print("[auth-test] 请求异常:", e)
    print("[auth-test] ==============================")
    print("[开始] 正在获取原神玩家数据...")

    # 1. 单独请求首页数据
    index_url = f"{API_BASE}/index?role_id={TARGET_UID}&server={TARGET_SERVER}"
    index_res = request_with_retry(
        "index",
        index_url,
        headers.copy()
    )

    time.sleep(2)

    # 2. 单独请求实时便笺数据
    note_url = f"{API_BASE}/dailyNote?role_id={TARGET_UID}&server={TARGET_SERVER}"
    note_res = request_with_retry(
        "dailyNote",
        note_url,
        headers.copy()
    )

    # 分开校验 index
    if not index_res or index_res.get("retcode") != 0:
        print(f"❌ 首页数据获取失败: {index_res.get('message', '无响应') if index_res else '网络错误'}")
        sys.exit(0)

    # 分开校验 dailyNote
    if not note_res or note_res.get("retcode") != 0:
        print(f"❌ 便笺数据获取失败: {note_res.get('message', '无响应') if note_res else '网络错误'}")
        sys.exit(0)

    print("✅ 数据获取成功")

    # 安全提取数据
    index_data = index_res.get("data") or {}
    note_data = note_res.get("data") or {}

    stats = index_data.get("stats") or {}
    avatars_list = index_data.get("avatars") or []

    player_name = index_data.get("nickname", "冒险者")
    player_level = index_data.get("level", 1)
    player_avatar = avatars_list[0].get("image", None) if avatars_list else None

    data = {
        "stats": stats,
        "daily_note": note_data,
        "player": {
            "name": player_name,
            "level": player_level,
            "uid": TARGET_UID,
            "avatar": player_avatar,
            "server": "天空岛" if TARGET_SERVER == "cn_gf01" else "世界树"
        },
        "avatars": [
            {
                "name": avatar.get("name", "未知"),
                "level": avatar.get("level", 1),
                "rarity": avatar.get("rarity", 4),
                "image": avatar.get("image", None)
            } for avatar in avatars_list   # 保存全部角色，前端自取前8个
        ],
        "last_updated": time.strftime("%Y-%m-%d %H:%M:%S")
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

    print(f"✅ 数据已保存到 data.json")

if __name__ == "__main__":
    main()