#!/usr/bin/env python3
"""从落雪查分器拉取舞萌 B50，生成主页用的 maimai.json。两种用法：

A. 实时接口（推荐）：常驻一个小服务，主页每次打开都拿到最新数据（最多 60 秒缓存）
  LXNS_DEV_TOKEN=... LXNS_FRIEND_CODE=... python3 update_maimai.py serve --port 8787
  nginx 里转发：location = /api/maimai.json { proxy_pass http://127.0.0.1:8787/maimai.json; }
  主页是 GitHub Pages，接口在别的域名时，把 index.html 里 #mai-root 的 data-src 改成
  "https://你的接口域名/api/maimai.json,assets/data/maimai.json"（读不到会退回静态文件）

B. 定时生成静态文件（比如 cron 每小时跑一次）：
  export LXNS_DEV_TOKEN=你的开发者 API 密钥      # 开发者面板里的，别写进前端
  export LXNS_FRIEND_CODE=你的好友码
  python3 update_maimai.py /var/www/miam1ku.cn/maimai.json

需要你在查分器的账号设置里允许第三方获取玩家信息和成绩
（文档里对应 allow_third_party_fetch_player / allow_third_party_fetch_scores）。
只用标准库，只发 GET 请求。
"""
import json, os, sys, tempfile, urllib.request

BASE = "https://maimai.lxns.net/api/v0/maimai"
DIFF = ["BASIC", "ADVANCED", "EXPERT", "MASTER", "Re:MASTER"]

def get(path, auth=True):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "maimai-homepage/1.0"})
    if auth:
        req.add_header("Authorization", os.environ["LXNS_DEV_TOKEN"])
    with urllib.request.urlopen(req, timeout=20) as r:
        body = json.load(r)
    if "success" not in body:  # 公共 API（曲目列表）直接返回数据，不带外层
        return body
    if not body["success"]:
        raise SystemExit(f"{path}: {body.get('code')} {body.get('message')}")
    return body.get("data")

def rank(a):
    for t, n in [(100.5, "SSS+"), (100, "SSS"), (99.5, "SS+"), (99, "SS"), (98, "S+"), (97, "S"), (94, "AAA"), (90, "AA"), (80, "A")]:
        if a >= t:
            return n
    return "B"

_levels = {"at": 0, "map": {}}

def levels():
    # 曲目定数一天才变一次，缓存 24 小时，别每次都拉全曲目表
    import time
    if time.time() - _levels["at"] > 86400 or not _levels["map"]:
        songs = get("/song/list?all=true", auth=False).get("songs", [])
        lv = {}
        for s in songs:
            for typ, ds in (s.get("difficulties") or {}).items():
                for d in ds:
                    lv[(s["id"], typ, d["difficulty"])] = d.get("level_value")
        _levels.update(at=time.time(), map=lv)
    return _levels["map"]

def build():
    fc = os.environ["LXNS_FRIEND_CODE"]
    player = get(f"/player/{fc}")
    bests = get(f"/player/{fc}/bests")
    lv = levels()

    def conv(x):
        a = float(x["achievements"])
        sid = x["id"] % 10000 if x["id"] < 100000 else x["id"]
        return {
            "id": sid, "title": x.get("song_name", ""), "type": x.get("type", "dx"),
            "difficulty": DIFF[x["level_index"]] if 0 <= x["level_index"] < 5 else str(x["level_index"]),
            "level_value": lv.get((sid, x.get("type"), x["level_index"])) or 0.0,
            "achievements": a, "rank": rank(a), "dx_rating": int(x.get("dx_rating", 0)),
            "fc": x.get("fc"), "fs": x.get("fs"),
            "jacket": f"https://assets.lxns.net/maimai/jacket/{sid}.png",
        }
    b15 = [conv(x) for x in bests.get("dx", [])]
    b35 = [conv(x) for x in bests.get("standard", [])]
    allb = b15 + b35
    data = {
        "source": "落雪咖啡屋 maimai DX 查分器 (maimai.lxns.net)",
        "updated_at": player.get("upload_time")
            or max((x.get("upload_time") or "" for x in bests.get("dx", []) + bests.get("standard", [])), default="")
            or __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(timespec="seconds"),
        "player": {
            "name": player.get("name", ""), "rating": player.get("rating", 0),
            "trophy": (player.get("trophy") or {}).get("name", ""), "star": player.get("star", 0),
            "icon": f"https://assets.lxns.net/maimai/icon/{(player.get('icon') or {}).get('id', 0)}.png",
            "since": os.environ.get("MAI_SINCE", "2026-11-23"),  # 入坑日期
        },
        "summary": {
            "b15_total": bests.get("dx_total", sum(s["dx_rating"] for s in b15)),
            "b35_total": bests.get("standard_total", sum(s["dx_rating"] for s in b35)),
            "b15_avg": round(sum(s["dx_rating"] for s in b15) / max(len(b15), 1), 1),
            "b35_avg": round(sum(s["dx_rating"] for s in b35) / max(len(b35), 1), 1),
            "max_level": max((s["level_value"] for s in allb), default=0),
            "count_ge_99": sum(s["achievements"] >= 99 for s in allb),
            "count_ge_97": sum(s["achievements"] >= 97 for s in allb),
        },
        "b15": b15, "b35": b35,
    }
    return data

def write(out):
    data = build()
    # 先写临时文件再替换，页面不会读到写了一半的 JSON；好友码不写进去
    d = os.path.dirname(os.path.abspath(out))
    with tempfile.NamedTemporaryFile("w", dir=d, delete=False, encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.chmod(f.name, 0o644)
    os.replace(f.name, out)
    print(f"ok: rating {data['player']['rating']}, {len(data['b15'])}+{len(data['b35'])} 首")

def serve(port):
    import time
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    cache = {"at": 0, "body": None}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?")[0] != "/maimai.json":
                self.send_error(404); return
            try:
                if time.time() - cache["at"] > 60 or cache["body"] is None:
                    cache["body"] = json.dumps(build(), ensure_ascii=False).encode()
                    cache["at"] = time.time()
            except BaseException as e:  # 拉取失败时继续给上一份
                if cache["body"] is None:
                    self.send_error(502, str(e)[:100]); return
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "public, max-age=30")
            self.send_header("Access-Control-Allow-Origin", os.environ.get("MAI_CORS_ORIGIN", "https://miam1ku.cn"))
            self.end_headers()
            self.wfile.write(cache["body"])

        def log_message(self, *a):
            pass

    print(f"serving on 127.0.0.1:{port}/maimai.json")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8787
        serve(port)
    else:
        write(sys.argv[1] if len(sys.argv) > 1 else "maimai.json")
