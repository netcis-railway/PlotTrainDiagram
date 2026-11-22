import csv
import io
import math
import re
from datetime import datetime
from itertools import islice
from typing import Literal

import pytz
from pydantic import BaseModel, Field

REQUIRED = ("time", "longitude", "latitude")
OPTIONAL = ("speed", "altitude", "longitudinal", "lateral", "heading", "roll")
ALIASES = (
    ("time", "timestamp", "datetime", "elapsedtime", "gpstime", "utctime", "sampleindex",
     "时间", "时间戳"),
    ("longitude", "lon", "lng", "gpslongitude", "gpslon", "经度"),
    ("latitude", "lat", "gpslatitude", "gpslat", "纬度"),
    ("speed", "speedkmh", "speedms", "velocity", "速度"),
    ("altitude", "elevation", "height", "海拔"),
    ("longitudinal", "longitudinalg", "longg", "纵向g"),
    ("lateral", "lateralg", "latg", "横向g"),
    ("heading", "course", "航向"),
    ("roll", "rollangle", "侧倾角"),
)
MAX_ROWS = 250_000
UNIT_SUFFIX = re.compile(r"\([^()]*\)$|\[[^\[\]]*\]$|（[^（）]*）$")


class Mapping(BaseModel):
    columns: dict[str, int] = Field(max_length=9)
    time_format: Literal["iso", "elapsed_s", "elapsed_ms", "epoch_s", "epoch_ms"] = "iso"
    timezone: str = "UTC"
    speed_unit: Literal["km/h", "m/s", "mph"] = "km/h"
    altitude_unit: Literal["m", "ft"] = "m"
    acceleration_unit: Literal["G", "m/s²"] = "G"
    angle_unit: Literal["degrees", "radians"] = "degrees"
    gap_seconds: float = Field(default=15, gt=0, le=86400)


def read_csv(content, encoding, delimiter):
    encodings = [encoding] if encoding != "auto" else ["utf-8-sig", "gb18030"]
    if encoding == "auto" and content.startswith((b"\xff\xfe", b"\xfe\xff")):
        encodings.insert(0, "utf-16")
    for candidate in encodings:
        try:
            decoded = content.decode(candidate)
            break
        except UnicodeError:
            continue
    else:
        raise ValueError("无法解码 CSV，请选择正确的编码")
    if "\x00" in decoded:
        raise ValueError("CSV 包含空字符，请检查编码")
    stream = io.StringIO(decoded, newline="")
    file_parameters = stream.readline().rstrip("\r\n")
    header_offset = stream.tell()
    if delimiter == "auto":
        try:
            delimiter = csv.Sniffer().sniff(stream.read(8192), delimiters=",;\t").delimiter
        except csv.Error:
            stream.seek(header_offset)
            header = stream.readline()
            delimiter = max(",;\t", key=header.count)
    stream.seek(header_offset)
    rows = csv.reader(stream, delimiter=delimiter, strict=True)
    headers = next(rows, [])
    if not 3 <= len(headers) <= 128 or any(len(header) > 200 for header in headers):
        raise ValueError("CSV 第二行应为表头，包含 3 至 128 个字段，单个表头最多 200 个字符")
    return candidate, delimiter, file_parameters, headers, rows


def normalize_header(name):
    return "".join(char for char in name.lower() if char.isalnum())


def preview(content, encoding, delimiter):
    encoding, delimiter, file_parameters, headers, rows = read_csv(content, encoding, delimiter)
    suggestions = {}
    normalized = [normalize_header(name) for name in headers]
    without_units = [normalize_header(UNIT_SUFFIX.sub("", name.strip())) for name in headers]
    for field, aliases in zip(REQUIRED + OPTIONAL, ALIASES, strict=True):
        matches = [index for index, name in enumerate(normalized) if name in aliases]
        if not matches:
            matches = [index for index, name in enumerate(without_units) if name in aliases]
        if len(matches) == 1:
            suggestions[field] = matches[0]
    return {
        "encoding": encoding, "delimiter": delimiter, "headers": headers,
        "file_parameters": file_parameters,
        "rows": [[value[:120] for value in row[:len(headers)]] for row in islice(rows, 12)],
        "suggestions": suggestions,
    }


def number(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Expected a finite number")
    return result


def stamp(value, mode, zone):
    if mode == "iso":
        parsed = datetime.fromisoformat(value.strip())
        if parsed.tzinfo is None:
            parsed = zone.localize(parsed, is_dst=None)
        return parsed.timestamp()
    result = number(value) / (1000 if mode.endswith("_ms") else 1)
    if mode.startswith("epoch"):
        datetime.fromtimestamp(result, pytz.UTC)
    return result


def metres(left, right):
    lat1, lat2 = map(math.radians, (left[2], right[2]))
    delta = math.radians(right[1] - left[1])
    chord = math.sin((lat2 - lat1) / 2) ** 2
    chord += math.cos(lat1) * math.cos(lat2) * math.sin(delta / 2) ** 2
    return 12_742_000 * math.asin(math.sqrt(min(1, chord)))


def analyze(content, encoding, delimiter, mapping, segments=None):
    _, _, file_parameters, headers, rows = read_csv(content, encoding, delimiter)
    segment_column = headers.index("REDAIMS segment") if "REDAIMS segment" in headers else None
    columns = mapping.columns
    if (
        not set(REQUIRED) <= columns.keys()
        or not columns.keys() <= set(REQUIRED + OPTIONAL)
        or len(set(columns.values())) != len(columns)
        or any(not 0 <= index < len(headers) for index in columns.values())
    ):
        raise ValueError("请选择有效且互不重复的时间、经度和纬度列")
    sample_index = headers[columns["time"]] == "Sample index" and segment_column is not None
    try:
        zone = pytz.timezone(mapping.timezone)
    except pytz.UnknownTimeZoneError as error:
        raise ValueError("请输入有效的 IANA 时区，如 Europe/London") from error
    factors = (
        {"km/h": 1, "m/s": 3.6, "mph": 1.609344}[mapping.speed_unit],
        0.3048 if mapping.altitude_unit == "ft" else 1,
        *([1 / 9.80665 if mapping.acceleration_unit == "m/s²" else 1] * 2),
        *([180 / math.pi if mapping.angle_unit == "radians" else 1] * 2),
    )
    points, issues = [], []
    invalid = unordered = duplicates = 0
    previous_time = None
    for index, row in enumerate(rows, 1):
        line = rows.line_num + 1
        if index > MAX_ROWS:
            raise ValueError(f"CSV 超过 {MAX_ROWS:,} 条记录")
        if not row or not any(value.strip() for value in row):
            continue
        try:
            timestamp = stamp(row[columns["time"]], mapping.time_format, zone)
            if abs(timestamp) > 1e12:
                raise ValueError("Time out of range")
        except (ValueError, IndexError, OverflowError, OSError, pytz.InvalidTimeError):
            invalid += 1
            if len(issues) < 12:
                issues.append({"line": line, "reason": "时间无效"})
            continue
        try:
            longitude, latitude = [number(row[columns[key]]) for key in REQUIRED[1:]]
            if not (-180 <= longitude <= 180 and -90 <= latitude <= 90):
                raise ValueError("Coordinate out of range")
        except (ValueError, IndexError):
            longitude = latitude = None
            invalid += 1
            if len(issues) < 12:
                issues.append({"line": line, "reason": "经纬度缺失或无效"})
        unordered += int(previous_time is not None and timestamp < previous_time)
        previous_time = timestamp
        point = [timestamp, longitude, latitude]
        for key, factor in zip(OPTIONAL, factors, strict=True):
            try:
                value = number(number(row[columns[key]]) * factor)
                point.append(value % 360 if key == "heading" else value)
            except (KeyError, ValueError, IndexError):
                point.append(None)
        segment = (
            row[segment_column] if segment_column is not None and segment_column < len(row)
            else segments.get(line) if segments else None
        )
        points.append((point, segment))
    valid = sum(point[1] is not None for point, _ in points)
    if not valid:
        raise ValueError("CSV 中没有同时包含有效时间和经纬度的记录")
    points.sort(key=lambda item: item[0][0])
    start, end = points[0][0][0], points[-1][0][0]
    previous = None
    distance = 0.0
    previous_segment = None
    for point, segment in points:
        point[0] = round(point[0] - start, 6)
        elapsed = point[0] - previous[0] if previous else 0
        duplicates += int(previous is not None and elapsed == 0)
        broken = (
            previous is None or previous[1] is None or point[1] is None
            or not 0 < elapsed <= mapping.gap_seconds or previous_segment != segment
        )
        if not broken:
            step = metres(previous, point)
            distance += step
            if "speed" not in columns and not sample_index:
                point[3] = step / elapsed * 3.6
        point.extend([round(distance, 2), broken])
        previous = point
        previous_segment = segment
    absolute = not mapping.time_format.startswith("elapsed")
    return {
        "file_parameters": file_parameters,
        "points": [point for point, _ in points],
        "summary": {
            "valid": valid, "invalid": invalid, "issues": issues, "unordered": unordered,
            "duplicates": duplicates, "duration": points[-1][0][0], "distance": round(distance, 2),
            "gap_seconds": mapping.gap_seconds,
            "segmented": segments is not None or segment_column is not None,
            "start": datetime.fromtimestamp(start, zone).isoformat() if absolute else None,
            "end": datetime.fromtimestamp(end, zone).isoformat() if absolute else None,
            "estimated_speed": "speed" not in columns and not sample_index,
            "sample_index": sample_index,
        },
    }
