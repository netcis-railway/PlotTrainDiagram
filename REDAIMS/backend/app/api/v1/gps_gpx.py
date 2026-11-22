import csv
import io
from xml.etree import ElementTree as ET

from app.api.v1.gps_csv import MAX_ROWS, Mapping, analyze


class TrackBuilder(ET.TreeBuilder):
    def doctype(self, name, public_id, system_id):
        raise ValueError("轨迹 XML 不支持 DTD")


def detect_format(content, filename, selected):
    if selected != "auto":
        return selected
    name = filename.lower()
    if name.endswith(".kmz") or content.startswith(b"PK\x03\x04"):
        return "kmz"
    if name.endswith((".kml", ".mkl")):
        return "kml"
    prefix = content[:8192].replace(b"\x00", b"").lower()
    if b"<kml" in prefix or b"opengis.net/kml" in prefix:
        return "kml"
    if name.endswith(".gpx") or content.lstrip(b"\xef\xbb\xbf \r\n\t").startswith(b"<"):
        return "gpx"
    return "p-gear"


def analyze_gpx(content, gap_seconds=15):
    try:
        root = ET.fromstring(content, parser=ET.XMLParser(target=TrackBuilder()))
    except ET.ParseError as error:
        raise ValueError(f"GPX XML 无法解析：{error}") from error
    if root.tag.rsplit("}", 1)[-1] != "gpx":
        raise ValueError("请选择包含 gpx 根元素的 GPX 文件")
    table = io.StringIO(newline="")
    writer = csv.writer(table)
    title = root.findtext("./{*}metadata/{*}name") or root.findtext("./{*}trk/{*}name") or ""
    table.write(title.replace("\r", " ").replace("\n", " ") + "\n")
    writer.writerow(("time", "longitude", "latitude", "altitude"))
    segments = {}
    count = 0
    for segment, node in enumerate(root.findall("./{*}trk/{*}trkseg")):
        for point in node.findall("./{*}trkpt"):
            count += 1
            if count > MAX_ROWS:
                raise ValueError(f"GPX 超过 {MAX_ROWS:,} 个轨迹点")
            time = (point.findtext("./{*}time") or "").strip()
            elevation = (point.findtext("./{*}ele") or "").strip()
            writer.writerow((" ".join(time.split()), point.get("lon"), point.get("lat"),
                             " ".join(elevation.split())))
            segments[count + 2] = segment
    if not count:
        raise ValueError("GPX 中没有 trkseg/trkpt 轨迹点")
    mapping = Mapping(
        columns=dict(time=0, longitude=1, latitude=2, altitude=3), gap_seconds=gap_seconds,
    )
    try:
        result = analyze(table.getvalue().encode(), "utf-8-sig", ",", mapping, segments=segments)
    except ValueError as error:
        raise ValueError(f"GPX 校验失败：{error}") from error
    for issue in result["summary"]["issues"]:
        issue["line"] -= 2
    return result
