import csv
import io
from datetime import datetime, timedelta
from xml.etree import ElementTree as ET

from app.api.v1.gps_csv import metres
from pydantic import BaseModel, Field


class Selection(BaseModel):
    version: str
    ranges: list[tuple[int, int]] = Field(min_length=1, max_length=500)


def selected_data(data, ranges):
    points = data["points"]
    previous_end = 0
    retained = []
    for start, end in ranges:
        if not previous_end <= start < end <= len(points):
            raise ValueError("片段范围无效或重叠")
        previous_end = end
        for index in range(start, end):
            point = points[index].copy()
            point[10] = point[10] or index == start
            retained.append(point)
    valid = sum(point[1] is not None for point in retained)
    if not valid:
        raise ValueError("保留的片段至少需要一个有效轨迹点")
    origin = retained[0][0]
    end = retained[-1][0]
    summary = data["summary"]
    absolute = datetime.fromisoformat(summary["start"]) if summary["start"] else None
    distance = 0.0
    previous = None
    duplicates = 0
    for point in retained:
        point[0] = round(point[0] - origin, 6)
        if previous is not None and point[0] == previous[0]:
            duplicates += 1
        if not point[10] and previous is not None:
            distance += metres(previous, point)
        elif summary["estimated_speed"]:
            point[3] = None
        point[9] = round(distance, 2)
        previous = point
    return {
        "start_offset": round(data.get("start_offset", 0) + origin, 6),
        "file_parameters": data.get("file_parameters", ""),
        "points": retained,
        "summary": {
            **summary, "valid": valid, "invalid": len(retained) - valid,
            "issues": [], "unordered": 0, "duplicates": duplicates,
            "segmented": True,
            "duration": round(end - origin, 6), "distance": round(distance, 2),
            "start": (absolute + timedelta(seconds=origin)).isoformat() if absolute else None,
            "end": (absolute + timedelta(seconds=end)).isoformat() if absolute else None,
        },
    }


def export_csv(data):
    output = io.StringIO(newline="")
    output.write(data["file_parameters"].replace("\r", " ").replace("\n", " ") + "\r\n")
    writer = csv.writer(output)
    start = data["summary"]["start"]
    absolute = datetime.fromisoformat(start) if start else None
    writer.writerow((
        "Sample index" if data["summary"].get("sample_index") else
        "Timestamp" if absolute else "Time (s)", "Longitude", "Latitude", "Speed (km/h)",
        "Altitude (m)", "Longitudinal G", "Lateral G", "Heading (deg)", "Roll Angle (deg)",
        "REDAIMS segment",
    ))
    segment = 0
    for point in data["points"]:
        segment += int(point[10])
        time = (absolute + timedelta(seconds=point[0])).isoformat() if absolute else point[0]
        writer.writerow((time, *point[1:9], segment))
    return output.getvalue().encode("utf-8-sig")


def export_gpx(data):
    root = ET.Element("gpx", xmlns="http://www.topografix.com/GPX/1/1",
                      version="1.1", creator="REDAIMS")
    track = ET.SubElement(root, "trk")
    if data["file_parameters"]:
        ET.SubElement(track, "name").text = data["file_parameters"]
    start = datetime.fromisoformat(data["summary"]["start"])
    segment = None
    for point in data["points"]:
        if point[1] is None:
            segment = None
            continue
        if segment is None or point[10]:
            segment = ET.SubElement(track, "trkseg")
        node = ET.SubElement(segment, "trkpt", lat=str(point[2]), lon=str(point[1]))
        if point[4] is not None:
            ET.SubElement(node, "ele").text = str(point[4])
        ET.SubElement(node, "time").text = (start + timedelta(seconds=point[0])).isoformat()
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
