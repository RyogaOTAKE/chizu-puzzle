#!/usr/bin/env python3
"""ちずパズルのピースデータを作る。

元データ: Natural Earth (パブリックドメイン)
  - 国: ne_50m_admin_0_countries / 都道府県: ne_10m_admin_1_states_provinces
  - 背景の陸地: ne_50m_land
  - 昔の国: Cliopatria (CC BY 4.0。出典の表示が要る)
変換: mapshaper (npx で取得。topology を保ったまま簡略化するので隣の国と境界がずれない)

使い方:  python3 chizu_build.py            (全部)
         python3 chizu_build.py history    (昔の国だけ。外したものの一覧も出る)
出力:    data/<セット>.json(セットごとに投影法を変える)

1ピースの形:
  {"id","name","d"(SVG path),"b"[x,y,w,h],"c"[x,y](ラベル位置),"n"[隣接ピースの添字]}
座標は「そのセットの範囲の幅 = 1000」の単位。y は下向き。
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "data"
CACHE = Path.home() / ".cache" / "chizu-build"
NE_URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/{}.geojson"
MAPSHAPER = ["npx", "--yes", "mapshaper@0.6"]

# ---------------------------------------------------------------- 国のデータ

# ピースにする種類(従属地域 Dependency は入れない)
COUNTRY_TYPES = {"Sovereign country", "Country", "Sovereignty", "Disputed", "Indeterminate"}
# 入れないもの(南極・無人地帯・ごく小さい王室属領など)
COUNTRY_EXCLUDE = {"ATA", "KAS", "IOT", "FLK", "JEY", "GGY", "IMN", "ABW", "CUW", "SXM"}
# 別の国に含めるもの(地図上の扱いを一般的な世界地図に合わせる)
COUNTRY_MERGE = {"SOL": "SOM", "CYN": "CYP", "HKG": "CHN", "MAC": "CHN", "ALD": "FIN"}
# 呼び名を通称に直す
COUNTRY_RENAME = {
    "USA": "アメリカ", "CHN": "中国", "TWN": "台湾", "KOR": "韓国", "PRK": "北朝鮮",
    "THA": "タイ", "MNG": "モンゴル", "MLI": "マリ", "KOS": "コソボ", "ZAF": "南アフリカ",
}
# 本土から遠く、大きい飛び地は別ピースにする(小さいものは捨てる)
# (アラスカは本土との距離の判定で「近い」に入り、アメリカのピースに含まれる)
EXCLAVE_NAMES = {"FRA": ("フランス領ギアナ", "s_america")}
# 面積(km²)がこれより小さい国はピースにしない(指でつまめない)
MIN_COUNTRY_KM2 = 2500

SUBREGION_TO_SET = {
    "Eastern Asia": "asia_east", "South-Eastern Asia": "asia_east",
    "Southern Asia": "asia_west", "Central Asia": "asia_west", "Western Asia": "asia_west",
    "Northern Europe": "europe", "Western Europe": "europe", "Southern Europe": "europe",
    "Eastern Europe": "europe",
    "Northern Africa": "africa", "Western Africa": "africa", "Middle Africa": "africa",
    "Eastern Africa": "africa", "Southern Africa": "africa",
    "Northern America": "n_america", "Central America": "n_america", "Caribbean": "n_america",
    "South America": "s_america",
    "Australia and New Zealand": "oceania", "Melanesia": "oceania", "Micronesia": "oceania",
    "Polynesia": "oceania",
}
# ロシアは大きすぎて地域の画面を壊すので、世界全体だけに入れる(地域では背景に出る)
WORLD_ONLY = {"RUS"}

# セット: (ファイル名, タイトル, 投影法, 簡略化の間隔[m], 背景の陸地を出すか)
COUNTRY_SETS = [
    ("world", "世界全体", "+proj=natearth +lon_0=0", 9000, False),
    ("asia_east", "東アジア・東南アジア", "+proj=lcc +lat_1=10 +lat_2=40 +lon_0=115", 3500, True),
    ("asia_west", "南アジア・中央アジア・西アジア", "+proj=lcc +lat_1=15 +lat_2=40 +lon_0=60", 3500, True),
    ("europe", "ヨーロッパ", "+proj=lcc +lat_1=40 +lat_2=60 +lon_0=15", 2500, True),
    ("africa", "アフリカ", "+proj=laea +lat_0=5 +lon_0=20", 3500, True),
    ("n_america", "北アメリカ・中央アメリカ", "+proj=lcc +lat_1=20 +lat_2=60 +lon_0=-95", 4000, True),
    ("s_america", "南アメリカ", "+proj=laea +lat_0=-20 +lon_0=-60", 3500, True),
    ("oceania", "オセアニア", "+proj=laea +lat_0=-20 +lon_0=155", 3500, True),
]

# ---------------------------------------------------------------- 昔の国

CLIO_SHA = "04b4e06bb4cce4f4834a057efbd23d4453619256"
CLIO_URL = f"https://raw.githubusercontent.com/Seshat-Global-History-Databank/cliopatria/{CLIO_SHA}/cliopatria.geojson.zip"
HISTORY_YEARS = [117, 1279, 1500, 1700]
# 面積(km²)がこれより小さい国はピースにしない。中世ヨーロッパの細かい領地が多く、つまめないため
MIN_HISTORY_KM2 = 10000
# 共有する国境がこれより短い(m)ときは隣とみなさない。元の線が粗く、角が触れただけのものを除く
MIN_BORDER_M = 15000
# これより離れた(度)領土は別ピースにする。1枚にすると、陸続きでない所まで隣になってしまう
FAR_DEG = 2.0
# 別ピースにした領土の呼び名: (国, 経度, 緯度, 呼び名)。空文字なら国の名前のまま、None なら外す(ほかの行と重複)
FAR_NAMES = [
    ("Kingdom of Denmark", 26, 59, "Estonia"), ("County of Flanders", 3, 47, "Nevers"),
    ("Old Kingdom of Norway", -19, 65, "Iceland"), ("Old Kingdom of Norway", -50, 63, "Greenland"),
    ("Capetian House of Anjou", 0, 48, "Anjou"), ("House of Habsburg", 8, 47, "Swabia"),
    ("Kingdom of England", 0, 44, "Gascony"),
    ("Kalmar Union", -19, 65, "Iceland"), ("Republic of Venice", 33, 35, "Cyprus"),
    ("Crown of Aragon", 9, 40, "Sardinia"), ("Crown of Aragon", 14, 37, "Sicily"),
    ("Crown of Castile", -70, 19, "Hispaniola"), ("Crown of Castile", -16, 28, "Canary Islands"),
    ("Denmark-Norway", -19, 65, "Iceland"), ("Sultanate of Johor", 109, -8, "Java"),
    ("Yarubid Dynasty", 39, -6, "Swahili Coast"), ("New France", -73, 19, "Saint-Domingue"),
    ("New France", -65, 45, "Acadia"), ("New France", -53, 5, "Guiana"),
    ("Spanish Empire", 123, 12, "Philippines"), ("Spanish Empire", -79, 22, "Cuba"),
    ("Spanish Empire", -84, 30, "Florida"), ("Spanish Empire", -69, 19, "Santo Domingo"),
    ("Spanish Empire", -16, 28, "Canary Islands"),
    ("Dutch East India Company", 128, -3, "Moluccas"), ("Dutch East India Company", 129, -8, "Banda Sea"),
    ("Dutch East India Company", 81, 8, None), ("Dutch East India Company", 121, -5, "Sulawesi"),
    ("Dutch East India Company", 100, -1, "Sumatra"),
    ("Republic of Venice", 23, 38, "Greece"), ("Ottoman Empire", 44, 12, "Zeila"),
    ("English Colonial Empire", -89, 17, "Belize"), ("English Colonial Empire", -75, 24, "Bahamas"),
    ("English Colonial Empire", -77, 18, "Jamaica"), ("English Colonial Empire", -53, 48, "Newfoundland"),
    ("Kingdom of Spain", 13, 42, "Italy"), ("Kingdom of Spain", 5, 50, "Netherlands"),
    ("Dutch Republic", -56, 6, "Suriname"), ("Dutch Republic", 5, 52, ""),
]
# 本国と植民地。陸路の旅で、離れていても行き来できる(同じ名前の国の領土どうしは書かなくてよい)
EMPIRES = [
    {"Kingdom of Spain", "Spanish Empire"},
    {"Kingdom of Portugal", "Portuguese Empire", "Portuguese Colonies"},
    {"Kingdom of England", "English Colonial Empire"},
    {"Kingdom of France", "New France", "French India"},
    {"Dutch Republic", "Dutch East India Company", "Dutch Ceylon", "Dutch Cape Colony", "Dutch Gold Coast"},
]

# ---------------------------------------------------------------- 都道府県

JP_PROJ = "+proj=lcc +lat_1=30 +lat_2=45 +lon_0=136"
JP_SIMPLIFY_M = 900
JP_REGION = {  # Natural Earth の region を「地方」に寄せる(佐賀・長崎は欠けているので補う)
    "Hokkaido": "hokkaido_tohoku", "Tohoku": "hokkaido_tohoku", "Kanto": "kanto",
    "Chubu": "chubu", "Kinki": "kinki", "Chugoku": "chugoku_shikoku",
    "Shikoku": "chugoku_shikoku", "Kyushu": "kyushu_okinawa", "Okinawa": "kyushu_okinawa",
}
JP_REGION_TITLES = {
    "hokkaido_tohoku": "北海道・東北", "kanto": "関東", "chubu": "中部", "kinki": "近畿",
    "chugoku_shikoku": "中国・四国", "kyushu_okinawa": "九州・沖縄",
}


# ---------------------------------------------------------------- 共通の道具

def fetch(name: str) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / f"{name}.geojson"
    if not p.exists():
        print(f"download {name}", file=sys.stderr)
        urllib.request.urlretrieve(NE_URL.format(name), p)
    return p


def polygons(geom: dict) -> list:
    if geom is None:
        return []
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    if geom["type"] == "MultiPolygon":
        return list(geom["coordinates"])
    return []


def ring_area_km2(ring: list) -> float:
    """経緯度のリングのおおよその面積(km²)。ピースの取捨にだけ使う"""
    lat0 = math.radians(sum(p[1] for p in ring) / len(ring))
    k = 111.32
    s = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        s += (x1 * math.cos(lat0) * k) * (y2 * k) - (x2 * math.cos(lat0) * k) * (y1 * k)
    return abs(s) / 2


def poly_area_km2(poly: list) -> float:
    return ring_area_km2(poly[0]) - sum(ring_area_km2(r) for r in poly[1:])


def bbox_lonlat(poly: list) -> tuple[float, float, float, float]:
    xs = [p[0] for p in poly[0]]
    ys = [p[1] for p in poly[0]]
    return min(xs), min(ys), max(xs), max(ys)


def bbox_gap_deg(a, b) -> float:
    """2つの bbox のすき間(度。経度は緯度で縮める)"""
    lat = math.radians((a[1] + a[3] + b[1] + b[3]) / 4)
    dx = max(0.0, max(a[0], b[0]) - min(a[2], b[2])) * math.cos(lat)
    dy = max(0.0, max(a[1], b[1]) - min(a[3], b[3]))
    return math.hypot(dx, dy)


def split_far(polys: list, min_gap: float, chain: bool = False,
              keep_ratio: float | None = None) -> tuple[list, list]:
    """本土(最大の多角形)の近くにあるものと、遠いものに分ける。

    chain: 近くの島から近くの島へと鎖のようにつながっていれば残す(インドネシアやフィリピンの島々)
    keep_ratio: 本土の面積のこの割合以上ある陸地は、遠くても残す(マレーシアの半島側とボルネオ側)
    """
    polys = sorted(polys, key=poly_area_km2, reverse=True)
    main_bb = bbox_lonlat(polys[0])
    main_area = poly_area_km2(polys[0])
    diag = math.hypot(main_bb[2] - main_bb[0], main_bb[3] - main_bb[1])
    near, rest = [polys[0]], []
    for p in polys[1:]:
        big = keep_ratio is not None and poly_area_km2(p) >= keep_ratio * main_area
        if big or bbox_gap_deg(bbox_lonlat(p), main_bb) <= max(0.25 * diag, min_gap):
            near.append(p)
        else:
            rest.append(p)
    if chain:
        kept_bbs = [bbox_lonlat(p) for p in near]
        changed = True
        while changed:
            changed = False
            for p in list(rest):
                bb = bbox_lonlat(p)
                if any(bbox_gap_deg(bb, k) <= min_gap for k in kept_bbs):
                    near.append(p)
                    rest.remove(p)
                    kept_bbs.append(bb)
                    changed = True
    return near, rest


def run_mapshaper(args: list[str]) -> None:
    r = subprocess.run(MAPSHAPER + args, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"mapshaper failed: {' '.join(args)}\n{r.stderr}")


def project(src: dict, proj: str, interval: int, tmp: Path, name: str,
            dissolve: bool = True, clip: list[float] | None = None, fill: bool = False) -> dict:
    """GeoJSON を投影・簡略化して返す(座標はメートル)。fill: 国どうしの細いすき間と重なりをならす"""
    inp = tmp / f"{name}-in.geojson"
    out = tmp / f"{name}-out.geojson"
    inp.write_text(json.dumps(src))
    args = ["-i", str(inp)]
    if fill:
        args += ["-clean", "snap-interval=0.05", "gap-fill-area=2000km2"]
    if dissolve:
        args += ["-dissolve2", "pid", "copy-fields=name,set"]
    args += ["-proj", proj]
    if clip:
        args += ["-clip", "bbox=" + ",".join(f"{v:.0f}" for v in clip)]
    args += ["-simplify", f"interval={interval}", "keep-shapes", "-clean",
             "-o", str(out), "format=geojson", "precision=1"]
    run_mapshaper(args)
    return json.loads(out.read_text())


# ---------------------------------------------------------------- 出力

class Frame:
    """メートル座標 → 幅1000の画面座標"""

    def __init__(self, bb: tuple[float, float, float, float], margin: float = 0.03):
        x0, y0, x1, y1 = bb
        mx, my = (x1 - x0) * margin, (y1 - y0) * margin
        self.x0, self.y1 = x0 - mx, y1 + my
        self.s = 1000 / ((x1 - x0) + 2 * mx)
        self.w = 1000.0
        self.h = ((y1 - y0) + 2 * my) * self.s
        self.bb_m = (x0 - mx, y0 - my, x1 + mx, y1 + my)

    def pt(self, x: float, y: float) -> tuple[float, float]:
        return round((x - self.x0) * self.s, 1), round((self.y1 - y) * self.s, 1)


def path_d(polys: list, fr: Frame) -> str:
    parts = []
    for poly in polys:
        for ring in poly:
            pts = [fr.pt(x, y) for x, y in ring]
            dedup = [pts[0]] + [p for a, p in zip(pts, pts[1:]) if p != a]
            if len(dedup) < 4:
                continue
            body = " ".join(f"{x:g} {y:g}" for x, y in dedup[:-1])
            parts.append(f"M{body}Z")
    return "".join(parts)


def proj_bbox(features: list) -> tuple[float, float, float, float]:
    xs, ys = [], []
    for f in features:
        for poly in polygons(f["geometry"]):
            for x, y in poly[0]:
                xs.append(x)
                ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)


def label_point(polys: list, fr: Frame) -> list[float]:
    """最大の多角形の重心(ラベル・ヒント用)"""
    best, best_a, best_c = None, -1.0, (0.0, 0.0)
    for poly in polys:
        ring = poly[0]
        a = cx = cy = 0.0
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
            cr = x1 * y2 - x2 * y1
            a += cr
            cx += (x1 + x2) * cr
            cy += (y1 + y2) * cr
        if abs(a) > best_a and a != 0:
            best, best_a, best_c = poly, abs(a), (cx / (3 * a), cy / (3 * a))
    return list(fr.pt(*best_c)) if best else [0, 0]


def build_pieces(feats: list, fr: Frame) -> list[dict]:
    # 境界を共有している(=同じ頂点を持つ)ピースを隣とみなす
    vert_owner: dict[tuple, set] = {}
    for i, f in enumerate(feats):
        for poly in polygons(f["geometry"]):
            for ring in poly:
                for x, y in ring:
                    vert_owner.setdefault((round(x), round(y)), set()).add(i)
    nbrs: list[set] = [set() for _ in feats]
    for owners in vert_owner.values():
        if len(owners) > 1:
            for i in owners:
                nbrs[i] |= owners - {i}
    out = []
    for i, f in enumerate(feats):
        ps = polygons(f["geometry"])
        xs = [fr.pt(x, y) for poly in ps for x, y in poly[0]]
        bx0, by0 = min(p[0] for p in xs), min(p[1] for p in xs)
        bx1, by1 = max(p[0] for p in xs), max(p[1] for p in xs)
        out.append({
            "id": f["properties"]["pid"],
            "name": f["properties"]["name"],
            "set": f["properties"].get("set"),
            "d": path_d(ps, fr),
            "b": [bx0, by0, round(bx1 - bx0, 1), round(by1 - by0, 1)],
            "c": label_point(ps, fr),
            "n": sorted(nbrs[i]),
        })
    return out


def background(proj: str, interval: int, fr: Frame, tmp: Path, name: str) -> str:
    land = json.loads(fetch("ne_50m_land").read_text())
    # 南極は使わない
    land["features"] = [f for f in land["features"]
                        if any(max(y for _, y in p[0]) > -60 for p in polygons(f["geometry"]))]
    x0, y0, x1, y1 = fr.bb_m
    pad = (x1 - x0) * 0.15
    res = project(land, proj, interval, tmp, name + "-land", dissolve=False,
                  clip=[x0 - pad, y0 - pad, x1 + pad, y1 + pad])
    return path_d([p for f in res["features"] for p in polygons(f["geometry"])], fr)


def write(name: str, payload: dict) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    p = OUT_DIR / f"{name}.json"
    p.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    print(f"{p.relative_to(HERE.parent)}: {len(payload['pieces'])} pieces, {p.stat().st_size // 1024} KB")


# ---------------------------------------------------------------- 国

def country_features() -> list[dict]:
    src = json.loads(fetch("ne_50m_admin_0_countries").read_text())
    by_pid: dict[str, dict] = {}
    for f in src["features"]:
        p = f["properties"]
        a3 = p["ADM0_A3"]
        if p["TYPE"] not in COUNTRY_TYPES or a3 in COUNTRY_EXCLUDE:
            continue
        pid = COUNTRY_MERGE.get(a3, a3)
        e = by_pid.setdefault(pid, {"polys": [], "name": None, "sub": None})
        e["polys"] += polygons(f["geometry"])
        if pid == a3:
            e["name"] = COUNTRY_RENAME.get(a3, p["NAME_JA"])
            e["sub"] = p["SUBREGION"]
    feats = []
    for pid, e in by_pid.items():
        # 飛び地として別ピースにするものは、残す判定より先に取り分ける
        polys = e["polys"]
        exclaves = []
        if pid in EXCLAVE_NAMES:
            _near, _far = split_far(polys, min_gap=2.0)
            main_area = poly_area_km2(_near[0])
            exclaves = [p for p in _far if poly_area_km2(p) > 0.05 * main_area]
            polys = [p for p in polys if p not in exclaves]
        near, far = split_far(polys, min_gap=2.0, chain=True, keep_ratio=0.1)
        if sum(poly_area_km2(p) for p in near) < MIN_COUNTRY_KM2:
            print(f"  skip (small): {e['name']}", file=sys.stderr)
            continue
        set_ = None if pid in WORLD_ONLY else SUBREGION_TO_SET.get(e["sub"])
        for poly in near:
            feats.append(_feat(pid, e["name"], set_, poly))
        for poly in exclaves:
            name, s = EXCLAVE_NAMES[pid]
            feats.append(_feat(pid + "_X", name, s, poly))
    return feats


def _feat(pid, name, set_, poly) -> dict:
    return {"type": "Feature", "properties": {"pid": pid, "name": name, "set": set_},
            "geometry": {"type": "Polygon", "coordinates": poly}}


def build_countries(tmp: Path) -> None:
    feats = country_features()
    for key, title, proj, interval, bg in COUNTRY_SETS:
        sel = feats if key == "world" else [f for f in feats if f["properties"]["set"] == key]
        res = project({"type": "FeatureCollection", "features": sel}, proj, interval, tmp, key)
        rf = sorted(res["features"], key=lambda f: f["properties"]["name"])
        fr = Frame(proj_bbox(rf))
        payload = {"id": key, "title": title, "w": fr.w, "h": round(fr.h, 1),
                   "pieces": build_pieces(rf, fr)}
        for p in payload["pieces"]:
            p.pop("set", None)
        if bg:
            # 背景は目安なので粗くてよい(ファイルを軽くする)
            payload["bg"] = background(proj, interval * 3, fr, tmp, key)
        write(key, payload)


# ---------------------------------------------------------------- 都道府県

def build_japan(tmp: Path) -> None:
    src = json.loads(fetch("ne_10m_admin_1_states_provinces").read_text())
    feats = []
    for f in src["features"]:
        p = f["properties"]
        if p.get("adm0_a3") != "JPN":
            continue
        region = JP_REGION.get(p.get("region") or "Kyushu")
        near, _far = split_far(polygons(f["geometry"]), min_gap=0.3)
        for poly in near:
            feats.append(_feat(p["iso_3166_2"], p["name_ja"], region, poly))
    res = project({"type": "FeatureCollection", "features": feats}, JP_PROJ, JP_SIMPLIFY_M, tmp, "japan")
    rf = sorted(res["features"], key=lambda f: f["properties"]["pid"])
    fr = Frame(proj_bbox(rf))
    pieces = build_pieces(rf, fr)
    for p in pieces:
        p["r"] = p.pop("set")
    payload = {"id": "japan", "title": "都道府県", "w": fr.w, "h": round(fr.h, 1),
               "regions": JP_REGION_TITLES, "pieces": pieces,
               "bg": background(JP_PROJ, 3000, fr, tmp, "japan")}
    write("japan", payload)


# ---------------------------------------------------------------- 昔の国

def long_borders(feats: list) -> list[set]:
    """国境(共有する線分)の長さの合計が MIN_BORDER_M 以上の相手"""
    seg_owner: dict[tuple, set] = {}
    for i, f in enumerate(feats):
        for poly in polygons(f["geometry"]):
            for ring in poly:
                pts = [(round(x), round(y)) for x, y in ring]
                for a, b in zip(pts, pts[1:]):
                    seg_owner.setdefault((min(a, b), max(a, b)), set()).add(i)
    length: dict[tuple, float] = {}
    for (a, b), owners in seg_owner.items():
        for i in owners:
            for j in owners - {i}:
                length[i, j] = length.get((i, j), 0.0) + math.dist(a, b)
    nbrs: list[set] = [set() for _ in feats]
    for (i, j), m in length.items():
        if m >= MIN_BORDER_M:
            nbrs[i].add(j)
    return nbrs


def clusters(polys: list) -> list[list]:
    """FAR_DEG 以内でつながる陸地をまとめる。面積の大きい順"""
    pts = [(bbox_lonlat(p), p[0][::max(1, len(p[0]) // 150)]) for p in polys]
    par = list(range(len(polys)))

    def find(i: int) -> int:
        while par[i] != i:
            i = par[i]
        return i

    def close(i: int, j: int) -> bool:
        return bbox_gap_deg(pts[i][0], pts[j][0]) <= FAR_DEG and any(
            math.hypot((a[0] - b[0]) * math.cos(math.radians(a[1])), a[1] - b[1]) <= FAR_DEG
            for a in pts[i][1] for b in pts[j][1])

    for i in range(len(polys)):
        for j in range(i):
            if find(i) != find(j) and close(i, j):
                par[find(i)] = find(j)
    groups: dict[int, list] = {}
    for i, p in enumerate(polys):
        groups.setdefault(find(i), []).append(p)
    return sorted(groups.values(), key=lambda c: -sum(map(poly_area_km2, c)))


def history_source() -> dict[int, list]:
    """年代ごとの国。元データは開くだけで1GB以上のメモリを使うので、必要な分を切り出して取っておく"""
    CACHE.mkdir(parents=True, exist_ok=True)
    cut = CACHE / f"cliopatria-{CLIO_SHA[:8]}-{'-'.join(map(str, HISTORY_YEARS))}.json"
    if not cut.exists():
        zp = CACHE / f"cliopatria-{CLIO_SHA}.zip"
        if not zp.exists():
            print("download cliopatria", file=sys.stderr)
            urllib.request.urlretrieve(CLIO_URL, zp)
        with zipfile.ZipFile(zp) as z:
            src = json.loads(z.read("cliopatria.geojson"))["features"]
        # 名前が括弧つきの行は、ほかの行をまとめた重複
        cut.write_text(json.dumps({y: [
            f for f in src if f["properties"]["Type"] == "POLITY" and not f["properties"]["Name"].startswith("(")
            and f["properties"]["FromYear"] <= y <= f["properties"]["ToYear"]] for y in HISTORY_YEARS}))
    return {int(y): fs for y, fs in json.loads(cut.read_text()).items()}


def ja_name(label: str) -> str:
    """元データの英語名(離れた領土は「国: 地名」)を、history_names.json で日本語の表示名にする"""
    names = json.loads((HERE / "history_names.json").read_text())
    name, _, place = label.partition(": ")
    return names["countries"][name]["ja"] + (f"({names['places'][place]})" if place else "")


def far_name(name: str, c: list, main: bool) -> str | None:
    bbs = [bbox_lonlat(p) for p in c]
    x = (min(b[0] for b in bbs) + max(b[2] for b in bbs)) / 2
    y = (min(b[1] for b in bbs) + max(b[3] for b in bbs)) / 2
    for n, lon, lat, label in FAR_NAMES:
        if n == name and abs(lon - x) < 3 and abs(lat - y) < 3:
            return label and f"{name}: {label}" or (name if label == "" else None)
    if not main:
        sys.exit(f"FAR_NAMES に呼び名が無い: {name} ({x:.0f},{y:.0f})")
    return name


def build_history(tmp: Path) -> None:
    src = history_source()
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(lambda y: build_year(y, src[y], tmp), HISTORY_YEARS))


def build_year(year: int, src: list, tmp: Path) -> None:
    proj, key, feats, group = "+proj=natearth +lon_0=0", f"h{year}", [], {}

    def log(why: str, name: str, km2: float) -> None:
        print(f"  {year} {why}: {name} {km2:.0f}km²", file=sys.stderr)

    for f in src:
        name = f["properties"]["Name"]
        if f["properties"]["Area"] < MIN_HISTORY_KM2:
            log("小さいので外す", name, f["properties"]["Area"])
            continue
        for k, c in enumerate(clusters(polygons(f["geometry"]))):
            km2 = sum(map(poly_area_km2, c))
            if k and km2 < MIN_HISTORY_KM2:
                if km2 >= 1000:
                    log("離れた小さい領土を外す", "%s (%.0f,%.0f)" % (name, *bbox_lonlat(c[0])[:2]), km2)
                continue
            label = far_name(name, c, k == 0)
            if label is None:
                continue
            group["h-" + label] = next((sorted(e)[0] for e in EMPIRES if name in e), name)
            # -dissolve2 が pid ごとにまとめるので、多角形ごとに分けて渡してよい
            feats += [_feat("h-" + label, label, None, q) for q in c]
    res = project({"type": "FeatureCollection", "features": feats}, proj, 6000, tmp, key, fill=True)
    rf = []
    for f in sorted(res["features"], key=lambda f: f["properties"]["name"]):
        m2 = sum(abs(_shoelace(p[0])) for p in polygons(f["geometry"]))
        # ほかの国と重なっていて、切れはししか残らなかったもの
        if m2 < MIN_HISTORY_KM2 / 2 * 1e6:
            log("重なりの残りが小さいので外す", f["properties"]["name"], m2 / 1e6)
        else:
            rf.append(f)
    fr = Frame(proj_bbox(rf))
    pieces = build_pieces(rf, fr)
    flights = [group[p["id"]] for p in pieces]
    for p, n, g in zip(pieces, long_borders(rf), flights):
        p.pop("set", None)
        p["name"] = ja_name(p["name"])   # 並べ替えが済んでから。id は英語のまま
        p["n"] = sorted(n)
        if flights.count(g) > 1:
            p["f"] = g   # 同じ f のピースどうしは、離れていても行き来できる
    write(key, {"id": key, "title": f"{year}年", "w": fr.w, "h": round(fr.h, 1), "pieces": pieces,
                "bg": background(proj, 9000, fr, tmp, key)})


def _shoelace(ring: list) -> float:
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:])) / 2


def main() -> None:
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        build_history(tmp)
        if sys.argv[1:] == ["history"]:
            return
        build_japan(tmp)
        build_countries(tmp)


if __name__ == "__main__":
    main()
