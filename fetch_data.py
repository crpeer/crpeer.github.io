# -*- coding: utf-8 -*-
import os
import sys
import time
import random
import hashlib
import requests
import json

TARGET_UID = "257999016"
TARGET_SERVER = "cn_gf01"
# 改用网页端 API
API_BASE = "https://api-takumi.mihoyo.com/game_record/genshin/api"
# 网页端 DS 的 salt
DS_SALT = "6s25p5ox5y14u1qpx1y"

TRANSIENT_HTTP_STATUS = {429, 500, 502, 503, 504}
TRANSIENT_RETCODE = {-1, -100}

def generate_ds() -> str:
    """生成网页端 DS（旧版），无需 body 和 query"""
    t = int(time.time())
    r = random.randint(100000, 200000)
    sign_source = f"salt={DS_SALT}&t={t}&r={r}"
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
            # 每次请求生成新的 DS
            headers["DS"] = generate_ds()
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
        sys.exit(0)

    print("[调试] Cookie 已传入")
    print(f"[调试] Cookie 长度: {len(cookie)}")

    # 网页端只需要 Cookie，不需要额外提取 ltoken
    headers = {
        "Cookie": cookie,
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Referer": "https://webstatic.mihoyo.com/",
        "Origin": "https://webstatic.mihoyo.com",
        "Accept": "application/json, text/plain, */*",
        "Accept-Encoding": "gzip, deflate, br",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Connection": "keep-alive",
    }

    print("[开始] 正在获取原神玩家数据...")

    # 注意：网页端接口参数可能不同，此处沿用原参数
    index_url = f"{API_BASE}/index?role_id={TARGET_UID}&server={TARGET_SERVER}"
    index_res = request_with_retry("index", index_url, headers.copy())
    time.sleep(2)

    note_url = f"{API_BASE}/dailyNote?role_id={TARGET_UID}&server={TARGET_SERVER}"
    note_res = request_with_retry("dailyNote", note_url, headers.copy())

    if not index_res or index_res.get("retcode") != 0:
        print(f"❌ 首页数据获取失败: {index_res.get('message', '无响应') if index_res else '网络错误'}")
        sys.exit(0)

    if not note_res or note_res.get("retcode") != 0:
        print(f"❌ 便笺数据获取失败: {note_res.get('message', '无响应') if note_res else '网络错误'}")
        sys.exit(0)

    print("✅ 数据获取成功")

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
            }
            for avatar in avatars_list
        ],
        "last_updated": time.strftime("%Y-%m-%d %H:%M:%S")
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

    print("✅ 数据已保存到 data.json")

if __name__ == "__main__":
    main()