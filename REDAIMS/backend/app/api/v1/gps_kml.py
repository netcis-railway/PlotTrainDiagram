import csv
import io
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipDataError

from app.api.v1.gps_csv import MAX_ROWS, Mapping, analyze
from app.api.v1.gps_gpx import TrackBuilder


def kmz_document(content, limit):
    try:
        with ZipFile(io.BytesIO(content)) as archive:
            entries = [entry for entry in archive.infolist()
                       if not entry.is_dir() and entry.filename.lower().endswith((".kml", ".mkl"))]
            main = [entry for entry in entries if entry.filename.lower() == "doc.kml"]
            if not main and len(entries) != 1:
                raise ValueError("KMZ 需要一个 doc.kml，或仅包含一个 KML 文件")
            entry = (main or entries)[0]
            if entry.file_size > limit:
                raise ValueError("KMZ 解压后的 KML 超过大小限制")
            with archive.open(entry) as stream:
                data = stream.read(limit + 1)
            if len(data) > limit:
                raise ValueError("KMZ 解压后的 KML 超过大小限制")
            return data
    except (BadZipFile, ZipDataError, RuntimeError, NotImplementedError, EOFError) as error:
        raise ValueError("无法读取 KMZ 压缩包") from error


def analyze_kml(content, gap_seconds=15):
    try:
        root = ET.fromstring(content, parser=ET.XMLParser(target=TrackBuilder()))
    except ET.ParseError as error:
        raise ValueError(f"KML XML 无法解析：{error}") from error
    if root.tag.rsplit("}", 1)[-1] != "kml":
        raise ValueError("请选择包含 kml 根元素的 KML 文件")
    track_tag = "{http://www.google.com/kml/ext/2.2}Track"
    coord_tag = "{http://www.google.com/kml/ext/2.2}coord"
    tracks = list(root.iter(track_tag))
    geometry = tracks or root.findall(".//{*}LineString")
    title = root.findtext("./{*}Document/{*}name") or root.findtext(".//{*}Placemark/{*}name") or ""
    table = io.StringIO(newline="")
    table.write(" ".join(title.split()) + "\n")
    writer = csv.writer(table)
    writer.writerow(("time", "longitude", "latitude", "altitude"))
    segments = {}
    for segment, node in enumerate(geometry):
        if tracks:
            coords = [(item.text or "").split() for item in node.findall(coord_tag)]
            stamps = [" ".join((item.text or "").split()) for item in node.findall("{*}when")]
            if len(stamps) != len(coords):
                raise ValueError("KML Track 的时间戳数量与坐标数量不一致")
        else:
            coords = [item.split(",") for item in (node.findtext("{*}coordinates") or "").split()]
            stamps = range(len(segments), len(segments) + len(coords))
        for stamp, coord in zip(stamps, coords, strict=True):
            if len(segments) >= MAX_ROWS:
                raise ValueError(f"KML 超过 {MAX_ROWS:,} 个轨迹点")
            writer.writerow((stamp, *(coord + ["", "", ""])[:3]))
            segments[len(segments) + 3] = segment
    if not segments:
        raise ValueError("KML 中没有可用的 Track 或 LineString")
    mapping = Mapping(
        columns=dict(time=0, longitude=1, latitude=2, altitude=3),
        time_format="iso" if tracks else "elapsed_s", gap_seconds=gap_seconds,
    )
    result = analyze(table.getvalue().encode(), "utf-8-sig", ",", mapping, segments=segments)
    for issue in result["summary"]["issues"]:
        issue["line"] -= 2
    if not tracks:
        for point in result["points"]:
            point[3] = None
        result["summary"].update(sample_index=True, estimated_speed=False)
    return result
