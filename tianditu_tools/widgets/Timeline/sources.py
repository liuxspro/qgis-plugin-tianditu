"""历史影像时间轴的数据源。

大多数省级节点的历史影像档期是固定的（图层名里带年份/季度），
山东则是按画布中心 + 层级实时查询 imgmeta，两者统一成同一套接口。
"""

import json
import re

from qgis.PyQt.QtCore import QDate

from ...qgis_utils import canvas_center_lonlat, canvas_zoom_level
from ...utils import PluginConfig, PluginDir

PROVINCE_FILE = "maps/tianditu_province.json"

# 山东天地图历史影像的 WMTS capabilities 服务
SD_HIS_WMTS_SERVER = "https://wmts.liuxs.pro/"
SD_IMG_META_URL = "https://service.sdmap.gov.cn/imgmeta?"
MAX_QUERY_LEVEL = 18

# 省级节点里只有影像/遥感类图层才有档期意义
IMAGERY_KEYWORDS = ("影像", "遥感")

_CN_QUARTER = {"一": 1, "二": 2, "三": 3, "四": 4}


def available_provinces():
    """山东（动态查询）+ 其余能从图层名解析出档期的省级节点"""
    provinces = ["山东"]
    for province in _province_names():
        if build_source(province).items():
            provinces.append(province)
    return provinces


def build_source(province):
    """按省份名构造数据源"""
    if province == "山东":
        return SdDynamicSource()
    return StaticSource(province, _province_entries(province))


def _province_names():
    path = PluginDir.joinpath(PROVINCE_FILE)
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)
    return [key.replace("天地图-", "") for key in data]


def _province_entries(province):
    path = PluginDir.joinpath(PROVINCE_FILE)
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)
    entries = []
    for item in data.get(f"天地图-{province}", []):
        name = item.get("name", "")
        uri = item.get("uri", "")
        if name and uri:
            entries.append((name, uri))
    return entries


class StaticSource:
    """固定档期：档期来自图层名，图层 uri 直接取自省份图层配置"""

    dynamic = False

    def __init__(self, province, entries):
        self.title = province
        self._entries = entries

    def items(self):
        items = []
        for name, uri in self._entries:
            if not any(word in name for word in IMAGERY_KEYWORDS):
                continue
            date = parse_province_date(name)
            if date is None:
                continue
            items.append({"date": date, "name": name, "uri": uri})
        items.sort(key=lambda item: item["date"])
        return items

    @staticmethod
    def layer_uri(item):
        return item["uri"]

    @staticmethod
    def layer_name(item):
        return item["name"]

    @staticmethod
    def describe(item):
        return item["name"]

    @staticmethod
    def status(count):
        return f"固定档期 {count} 档，点击圆点切换"


class SdDynamicSource:
    """山东天地图：档期随画布中心与层级变化，需要实时查询"""

    dynamic = True
    title = "山东"

    def __init__(self):
        self.conf = PluginConfig()

    @property
    def tk(self):
        return self.conf.get_value("Other/sd_tk") or ""

    def items(self):
        return []

    def prepare(self, iface):
        """构造查询请求，返回 (key, url)；无法查询时返回 (None, 提示文案)"""
        if not self.tk:
            return None, "未配置 Token，请先在「天地图·山东」面板中设置"
        point = canvas_center_lonlat(iface)
        level = canvas_zoom_level(iface)
        if level > MAX_QUERY_LEVEL:
            return None, f"当前缩放级别 {level} 超过 {MAX_QUERY_LEVEL} 级，请放大后再试"
        key = (round(point[0], 4), round(point[1], 4), level)
        url = SD_IMG_META_URL
        url += f"wktpoint=POINT({point[0]} {point[1]})&level={level}&tk={self.tk}"
        return key, url

    @staticmethod
    def parse(data, key):
        """解析 imgmeta 返回，返回 (档期列表, 状态文案)"""
        if not isinstance(data, list):
            return [], "查询出错，请检查画布中心是否在山东省境内"
        his_data = [d for d in data if "hisimage" in str(d.get("url", ""))]
        his_data.sort(key=lambda d: str(d.get("st", "")))
        if not his_data:
            return [], "当前画布中心附近没有历史影像"
        lon, lat, level = key
        status = f"画布中心 {lon:.4f}, {lat:.4f} · {level} 级 · {len(his_data)} 档影像"
        return his_data, status

    def layer_uri(self, item):
        mapid = str(item.get("url", "")).rsplit("/", maxsplit=1)[-1]
        return get_sd_his_uri(self.tk, mapid, str(item.get("el", "")))

    @staticmethod
    def layer_name(item):
        name = item.get("name") or str(item.get("url", "")).rsplit("/", maxsplit=1)[-1]
        return f"山东 - {name}"

    @staticmethod
    def describe(item):
        parts = [_format_st(str(item.get("st", "")))]
        if item.get("reso"):
            parts.append(f"{item['reso']} m")
        return " · ".join(parts)


def get_sd_his_uri(tk: str, mapid: str, el: str) -> str:
    """山东天地图历史影像的 WMTS 图层 uri"""
    # 为山东天地图历史影像写了一个简单的 WMTS Capabilities 生成服务
    # 源代码见 https://github.com/liuxspro/wmts/blob/main/src/server.ts
    cap_url = f"{SD_HIS_WMTS_SERVER}tianditu/sdhis/{mapid}/{el}?tk%3D{tk}"
    uri = f"crs=EPSG:4490&format=image/jpeg&layers={mapid}"
    uri += f"&styles=default&tileMatrixSet=CGCS2000QuadF3T{el}&url={cap_url}"
    return uri


def parse_province_date(name: str):
    """从省份影像图层名里解析档期日期，解析不出返回 None

    支持：`2024年1-4月`、`2024年4季度`、`2024年第四季度`、`2002-2004`、
    `1998_2003`、`60年代`、裸年份 `2024`。
    """
    match = re.search(r"(\d{4})\s*年?\s*(\d{1,2})\s*[-_~～至]\s*(\d{1,2})\s*月", name)
    if match:
        return QDate(int(match.group(1)), int(match.group(2)), 1)
    match = re.search(r"(\d{4})\s*年?\s*(?:第)?\s*([1-4一二三四])\s*季度", name)
    if match:
        return QDate(int(match.group(1)), (_quarter(match.group(2)) - 1) * 3 + 1, 1)
    match = re.search(r"(\d{4})\s*[-_~～至]\s*(\d{4})", name)
    if match:
        return QDate(int(match.group(1)), 1, 1)
    match = re.search(r"(\d{2})\s*年代", name)
    if match:
        return QDate(1900 + int(match.group(1)), 1, 1)
    match = re.search(r"(\d{4})", name)
    if match:
        return QDate(int(match.group(1)), 1, 1)
    return None


def _quarter(token: str) -> int:
    return _CN_QUARTER[token] if token in _CN_QUARTER else int(token)


def _format_st(value: str) -> str:
    """imgmeta 返回的 201304 形式的日期 -> 2013-04"""
    if len(value) >= 6:
        return f"{value[:4]}-{value[4:6]}"
    return value
