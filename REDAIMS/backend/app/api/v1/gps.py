import csv
import hashlib
import json
import re
import shutil
import struct
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import Literal
from urllib.parse import unquote
from uuid import UUID, uuid4

from app.api.v1.gps_csv import Mapping, analyze, preview
from app.api.v1.gps_gpx import analyze_gpx, detect_format
from app.api.v1.gps_kml import analyze_kml, kmz_document
from app.api.v1.gps_sections import Selection, export_csv, export_gpx, selected_data
from app.core.config import Settings
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field, ValidationError
from starlette.concurrency import run_in_threadpool

CSV_LIMIT = 32 * 1024 * 1024
PNG_LIMIT = 12 * 1024 * 1024
Encoding = Literal["auto", "utf-8-sig", "gb18030", "utf-16"]
Delimiter = Literal["auto", ",", ";", "\t"]
TrackFormat = Literal["auto", "p-gear", "gpx", "kml", "kmz"]


class Name(BaseModel):
    name: str = Field(min_length=1, max_length=120, pattern=r"\S")


class SectionCreate(Selection, Name):
    pass


class EditSave(Selection):
    target: Literal["working", "original"]


def directory_name(value):
    name = value.strip()
    if (
        not name or name.startswith(".") or name.endswith(".")
        or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
        or re.fullmatch(
            r"(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(\..*)?", name, re.I,
        )
    ):
        raise HTTPException(422, "名称包含文件系统保留字符或名称")
    return name


def named_path(parent, name, current=None):
    path = parent / directory_name(name)
    if any(item.name.casefold() == path.name.casefold() and item != current
           for item in parent.glob("*")):
        raise HTTPException(409, f"名称已存在：{path.name}")
    return path


def locate(parent, identity, metadata):
    for folder in parent.glob("*/"):
        if (folder.resolve().parent != parent.resolve() or folder.name.startswith(".")
                or not (folder / metadata).is_file()):
            continue
        if read(folder / metadata)["id"] == identity.hex:
            return folder
    raise HTTPException(404, "GPS 记录不存在")


def rename(folder, metadata, name):
    updated = named_path(folder.parent, name, folder)
    record = read(folder / metadata)
    record["name"] = updated.name
    folder.rename(updated)
    try:
        write_json(updated / metadata, record)
    except OSError:
        updated.rename(folder)
        raise
    return record


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise HTTPException(404, "GPS 记录不存在") from error


def write(path, content):
    temporary = path.with_name(f".{uuid4().hex}.tmp")
    try:
        temporary.write_bytes(content)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_json(path, data):
    write(path, json.dumps(data, ensure_ascii=False, allow_nan=False).encode())


def create(parent, filename, name):
    identity = uuid4().hex
    target = named_path(parent, name)
    target.mkdir(parents=True)
    record = {"id": identity, "name": name.strip(), "created": datetime.now(UTC).isoformat()}
    write_json(target / filename, record)
    return record


async def body(request, limit):
    content = bytearray()
    async for block in request.stream():
        if len(content) + len(block) > limit:
            raise HTTPException(413, "文件超过大小限制")
        content.extend(block)
    return bytes(content)


def parse_csv(parser, *args):
    try:
        return parser(*args)
    except (ValueError, csv.Error, OverflowError, OSError) as error:
        raise HTTPException(422, str(error)) from error


def router(settings: Settings):
    api = APIRouter(prefix="/api/v1/gps", tags=["gps"])
    root = settings.gps_data or settings.database.parent / "GPSdata"
    lock = RLock()

    def owner(
        x_gps_key: str = Header(default=""), x_gps_user: str = Header(default="localuser"),
    ) -> Path:
        if not re.fullmatch(r"[a-f0-9]{64}", x_gps_key):
            raise HTTPException(401, "缺少 GPS 工作区访问密钥")
        user = root / directory_name(unquote(x_gps_user))
        if user.is_symlink() or user.resolve().parent != root.resolve():
            raise HTTPException(422, "GPS 用户目录无效")
        if user.name != "localuser" and not (user / ".profile.json").is_file():
            raise HTTPException(404, "GPS 用户不存在")
        return user

    def test_path(user, line_id, test_id):
        return locate(locate(user, line_id, "line.json"), test_id, "test.json")

    @api.get("/users")
    def users(user: Path = Depends(owner)):
        names = sorted(
            folder.name for folder in root.glob("*/")
            if not folder.is_symlink() and (folder / ".profile.json").is_file()
            and folder.name != "localuser"
        )
        return ["localuser", *names]

    @api.post("/users", status_code=201)
    def add_user(payload: Name, user: Path = Depends(owner)):
        with lock:
            name = directory_name(payload.name)
            if name.casefold() == "localuser":
                raise HTTPException(409, "用户 localuser 已存在")
            folder = named_path(root, name)
            folder.mkdir(parents=True)
            write_json(folder / ".profile.json", {"name": name})
            return {"name": name}

    def migrate_legacy(user, key):
        legacy = root / hashlib.sha256(key.encode()).hexdigest()
        if user.name != "localuser" or legacy.is_symlink():
            return
        for folder in legacy.glob("*/"):
            if folder.is_symlink() or not (folder / "line.json").is_file():
                continue
            for test in folder.glob("*/"):
                if not test.is_symlink() and (test / "test.json").is_file():
                    migrate_entry(test, folder, "test.json")
            migrate_entry(folder, user, "line.json")

    def migrate_entry(entry, parent, metadata):
        record = read(entry / metadata)
        try:
            name = directory_name(record["name"])
        except HTTPException:
            name = entry.name
        try:
            target = named_path(parent, name, entry)
        except HTTPException:
            target = named_path(parent, f"{name[:105]} ({record['id'][:8]})", entry)
        parent.mkdir(parents=True, exist_ok=True)
        entry.rename(target)
        record["name"] = target.name
        write_json(target / metadata, record)

    def list_sections(path):
        sections = []
        versions = {}
        for folder in (path / "sections").glob("*/"):
            if folder.name.startswith(".") or not (folder / "section.json").is_file():
                continue
            section = read(folder / "section.json")
            if "start_time" not in section:
                version = section["version"]
                source = path / "versions" / version / "data.json"
                if version not in versions:
                    versions[version] = read(source) if source.is_file() else None
                data = versions[version]
                index = section["ranges"][0][0]
                section["start_time"] = (
                    data.get("start_offset", 0) + data["points"][index][0] if data else None
                )
            sections.append(section)
        return sorted(sections, key=lambda section: (
            section["start_time"] is None, section["start_time"] or 0,
            section["name"].casefold(),
        ))

    def detail(path):
        meta = read(path / "test.json")
        charts = [
            read(folder / "chart.json") for folder in (path / "charts").glob("*/")
            if (folder / "chart.json").is_file()
        ]
        return {
            **meta, "charts": sorted(charts, key=lambda chart: chart["created"], reverse=True),
            "sections": list_sections(path),
        }

    def original(path, meta):
        extension = {"gpx": "gpx", "kml": "kml", "kmz": "kmz"}.get(meta.get("format"), "csv")
        return path / "versions" / (meta.get("source_version") or meta["version"]) / (
            f"source.{extension}"
        )

    def response(path, meta, data):
        source = str(original(path, meta).relative_to(root)) if meta.get("version") else None
        work = path / "versions" / meta["version"] / "data.json" if source else None
        return {
            "test": meta, "data": data, "source_path": source,
            "working_path": str(work.relative_to(root)) if work else None,
        }

    def save_source(path, meta, content, filename, track_format, config, result):
        version = uuid4().hex
        meta.pop("source_version", None)
        meta.update(version=version, filename=filename, config=config, format=track_format)
        source = original(path, meta)
        source.parent.mkdir(parents=True)
        try:
            write(source, content)
            write_json(source.parent / "data.json", result)
            write_json(source.parent / "import.json", {
                "filename": filename, "config": config, "format": track_format,
                "file_parameters": result.get("file_parameters", ""),
            })
            write_json(path / "test.json", meta)
        except OSError:
            shutil.rmtree(source.parent, ignore_errors=True)
            raise
        return response(path, detail(path), result)

    def analyze_source(content, track_format, config):
        if track_format == "gpx":
            return parse_csv(analyze_gpx, content, config.get("gap_seconds", 15))
        if track_format in ("kml", "kmz"):
            if track_format == "kmz":
                content = parse_csv(kmz_document, content, CSV_LIMIT)
            return parse_csv(analyze_kml, content, config.get("gap_seconds", 15))
        options = Mapping.model_validate(config)
        return parse_csv(analyze, content, config["encoding"], config["delimiter"], options)

    @api.get("")
    def tree(user: Path = Depends(owner), x_gps_key: str = Header(default="")):
        with lock:
            migrate_legacy(user, x_gps_key)
            lines = []
            for folder in user.glob("*/"):
                if folder.is_symlink() or not (folder / "line.json").is_file():
                    continue
                tests = [
                    {**{key: entry[key] for key in ("id", "name", "created")},
                     "sections": list_sections(target)}
                    for target in folder.glob("*/")
                    if not target.is_symlink() and not target.name.startswith(".")
                    and (target / "test.json").is_file()
                    for entry in [read(target / "test.json")]
                ]
                lines.append({**read(folder / "line.json"), "tests": tests})
            return {
                "lines": lines, "tiles": settings.gps_tiles,
                "attribution": settings.gps_attribution,
                "basemaps": settings.gps_basemaps,
                "default_basemap": settings.gps_default_basemap,
            }

    @api.post("/lines", status_code=201)
    def add_line(payload: Name, user: Path = Depends(owner)):
        with lock:
            return create(user, "line.json", payload.name)

    @api.patch("/lines/{line_id}")
    def rename_line(line_id: UUID, payload: Name, user: Path = Depends(owner)):
        with lock:
            return rename(locate(user, line_id, "line.json"), "line.json", payload.name)

    @api.post("/lines/{line_id}/tests", status_code=201)
    def add_test(line_id: UUID, payload: Name, user: Path = Depends(owner)):
        with lock:
            line = locate(user, line_id, "line.json")
            return create(line, "test.json", payload.name)

    test_url = "/lines/{line_id}/tests/{test_id}"

    @api.get(test_url)
    def get_test(line_id: UUID, test_id: UUID, user: Path = Depends(owner)):
        with lock:
            path = test_path(user, line_id, test_id)
            meta = detail(path)
            version = meta.get("version")
            data = read(path / "versions" / version / "data.json") if version else None
            return response(path, meta, data)

    @api.patch(test_url)
    def rename_test(line_id: UUID, test_id: UUID, payload: Name, user: Path = Depends(owner)):
        with lock:
            return rename(test_path(user, line_id, test_id), "test.json", payload.name)

    @api.delete(test_url)
    def delete_test(line_id: UUID, test_id: UUID, user: Path = Depends(owner)):
        with lock:
            path = test_path(user, line_id, test_id)
            read(path / "test.json")
            removed = path.with_name(f".deleted-{uuid4().hex}")
            path.rename(removed)
        shutil.rmtree(removed, ignore_errors=True)
        return {"deleted": True}

    @api.post(test_url + "/preview")
    async def preview_csv(
        line_id: UUID, test_id: UUID, request: Request,
        encoding: Encoding = "auto", delimiter: Delimiter = "auto",
        filename: str = "", format: TrackFormat = "auto",
        user: Path = Depends(owner),
    ):
        read(test_path(user, line_id, test_id) / "test.json")
        content = await body(request, CSV_LIMIT)
        track_format = detect_format(content, filename, format)
        if track_format != "p-gear":
            result = await run_in_threadpool(analyze_source, content, track_format, {})
            return {"format": track_format, "file_parameters": result["file_parameters"],
                    "summary": result["summary"]}
        result = await run_in_threadpool(parse_csv, preview, content, encoding, delimiter)
        return {**result, "format": track_format}

    @api.post(test_url + "/import")
    async def import_csv(
        line_id: UUID, test_id: UUID, request: Request, filename: str, mapping: str = "{}",
        encoding: Encoding = "auto", delimiter: Delimiter = "auto", format: TrackFormat = "auto",
        expected_version: str = "", commit: bool = False, user: Path = Depends(owner),
    ):
        path = test_path(user, line_id, test_id)
        read(path / "test.json")
        if not filename or len(filename) > 255:
            raise HTTPException(422, "文件名无效")
        content = await body(request, CSV_LIMIT)
        track_format = detect_format(content, filename, format)
        try:
            config = (
                {"gap_seconds": 15} if track_format != "p-gear"
                else {**Mapping.model_validate_json(mapping).model_dump(),
                      "encoding": encoding, "delimiter": delimiter}
            )
        except ValidationError as error:
            raise HTTPException(422, "CSV 字段映射或解析配置无效") from error
        result = await run_in_threadpool(analyze_source, content, track_format, config)
        if not commit:
            return result["summary"]

        def save():
            with lock:
                path = test_path(user, line_id, test_id)
                meta = read(path / "test.json")
                if meta.get("version", "") != expected_version:
                    raise HTTPException(409, "当前数据已变更，请刷新后重试")
                return save_source(path, meta, content, filename, track_format, config, result)

        return await run_in_threadpool(save)

    @api.post(test_url + "/reload-source")
    def reload_source(
        line_id: UUID, test_id: UUID, expected_version: str, user: Path = Depends(owner),
    ):
        with lock:
            path = test_path(user, line_id, test_id)
            meta = read(path / "test.json")
            if not expected_version or meta.get("version") != expected_version:
                raise HTTPException(409, "当前数据已变更，请刷新后重试")
            try:
                with original(path, meta).open("rb") as source:
                    content = source.read(CSV_LIMIT + 1)
            except FileNotFoundError as error:
                raise HTTPException(404, "找不到当前原始文件") from error
            if len(content) > CSV_LIMIT:
                raise HTTPException(413, "文件超过大小限制")
            track_format = meta.get("format", "p-gear")
            result = analyze_source(content, track_format, meta["config"])
            return save_source(
                path, meta, content, meta["filename"], track_format, meta["config"], result,
            )

    def selection(path, payload):
        meta = read(path / "test.json")
        if meta.get("version") != payload.version:
            raise HTTPException(409, "当前数据已变更，请刷新后重新编辑")
        data = read(path / "versions" / payload.version / "data.json")
        return parse_csv(selected_data, data, payload.ranges)

    def csv_download(data):
        return Response(
            export_csv(data), media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="gps-track.csv"'},
        )

    def section_path(user, line_id, test_id, section_id):
        parent = test_path(user, line_id, test_id) / "sections"
        return locate(parent, section_id, "section.json")

    @api.post(test_url + "/save-edits")
    def save_edits(line_id: UUID, test_id: UUID, payload: EditSave, user: Path = Depends(owner)):
        with lock:
            path = test_path(user, line_id, test_id)
            data = selection(path, payload)
            meta = read(path / "test.json")
            if payload.target == "original" and meta.get("format") in ("kml", "kmz"):
                raise HTTPException(422, "KML / KMZ 编辑结果可保存到工作数据或导出 CSV")
            old_work = path / "versions" / payload.version / "data.json"
            if len(data["points"]) == len(read(old_work)["points"]):
                raise HTTPException(422, "请先删除至少一个片段")
            original_file = original(path, meta)
            meta["source_version"] = meta.get("source_version") or payload.version
            meta["version"] = uuid4().hex
            work = path / "versions" / meta["version"]
            work.mkdir(parents=True)
            previous_source = None
            try:
                for section in detail(path)["sections"]:
                    folder = section_path(user, line_id, test_id, UUID(section["id"]))
                    if "start_time" not in read(folder / "section.json"):
                        write_json(folder / "section.json", section)
                write_json(work / "data.json", data)
                if payload.target == "original":
                    previous_source = original_file.read_bytes()
                    if meta.get("format") == "gpx":
                        content = export_gpx(data)
                    else:
                        content = export_csv(data)
                        meta["config"] = {
                            **meta["config"], "columns": dict(zip(
                                ("time", "longitude", "latitude", "speed", "altitude",
                                 "longitudinal", "lateral", "heading", "roll"), range(9),
                                strict=True,
                            )),
                            "encoding": "utf-8-sig", "delimiter": ",",
                            "time_format": "iso" if data["summary"]["start"] else "elapsed_s",
                            "speed_unit": "km/h", "altitude_unit": "m",
                            "acceleration_unit": "G", "angle_unit": "degrees",
                        }
                    write(original_file, content)
                write_json(path / "test.json", meta)
            except (OSError, ValueError):
                if previous_source is not None:
                    write(original_file, previous_source)
                shutil.rmtree(work, ignore_errors=True)
                raise
            old_work.unlink(missing_ok=True)
            return response(path, detail(path), data)

    @api.post(test_url + "/export")
    def export_edit(line_id: UUID, test_id: UUID, payload: Selection, user: Path = Depends(owner)):
        with lock:
            data = selection(test_path(user, line_id, test_id), payload)
        return csv_download(data)

    @api.post(test_url + "/sections", status_code=201)
    def save_section(
        line_id: UUID, test_id: UUID, payload: SectionCreate, user: Path = Depends(owner),
    ):
        with lock:
            path = test_path(user, line_id, test_id)
            data = selection(path, payload)
            parent = path / "sections"
            target = named_path(parent, payload.name)
            temporary = parent / f".creating-{uuid4().hex}"
            temporary.mkdir(parents=True)
            record = {
                "id": uuid4().hex, "name": target.name, "version": payload.version,
                "ranges": payload.ranges, "created": datetime.now(UTC).isoformat(),
                "start_time": data["start_offset"],
            }
            try:
                write(temporary / "source.csv", export_csv(data))
                write_json(temporary / "data.json", data)
                write_json(temporary / "section.json", record)
                temporary.rename(target)
            finally:
                if temporary.exists():
                    shutil.rmtree(temporary, ignore_errors=True)
            return record

    @api.get(test_url + "/sections/{section_id}")
    def get_section(line_id: UUID, test_id: UUID, section_id: UUID, user: Path = Depends(owner)):
        with lock:
            folder = section_path(user, line_id, test_id, section_id)
            return {"section": read(folder / "section.json"), "data": read(folder / "data.json")}

    @api.patch(test_url + "/sections/{section_id}")
    def rename_section(
        line_id: UUID, test_id: UUID, section_id: UUID, payload: Name, user: Path = Depends(owner),
    ):
        with lock:
            folder = section_path(user, line_id, test_id, section_id)
            return rename(folder, "section.json", payload.name)

    @api.get(test_url + "/sections/{section_id}/export")
    def export_section(line_id: UUID, test_id: UUID, section_id: UUID, user: Path = Depends(owner)):
        with lock:
            folder = section_path(user, line_id, test_id, section_id)
            return csv_download(read(folder / "data.json"))

    @api.post(test_url + "/charts", status_code=201)
    async def save_chart(
        line_id: UUID, test_id: UUID, request: Request, version: str,
        kind: Literal["map", "series"], settings_json: str = "{}", user: Path = Depends(owner),
    ):
        content = await body(request, PNG_LIMIT)
        signature = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"
        if len(content) < 33 or not content.startswith(signature):
            raise HTTPException(422, "图表必须为 PNG")
        width, height = struct.unpack(">II", content[16:24])
        if not (0 < width <= 4096 and 0 < height <= 4096):
            raise HTTPException(422, "PNG 图表尺寸超出限制")
        try:
            chart_settings = json.loads(settings_json)
            json.dumps(chart_settings, allow_nan=False)
        except ValueError as error:
            raise HTTPException(422, "图表参数无效") from error
        if not isinstance(chart_settings, dict) or len(settings_json) > 2000:
            raise HTTPException(422, "图表参数无效")
        with lock:
            path = test_path(user, line_id, test_id)
            meta = read(path / "test.json")
            if meta.get("version") != version:
                raise HTTPException(409, "当前数据已变更，请刷新后重试")
            chart_id = uuid4().hex
            folder = path / "charts" / chart_id
            folder.mkdir(parents=True)
            chart = {
                "id": chart_id, "kind": kind, "version": version,
                "created": datetime.now(UTC).isoformat(), "settings": chart_settings,
            }
            write(folder / "chart.png", content)
            write_json(folder / "chart.json", chart)
            return chart

    @api.get(test_url + "/charts/{chart_id}")
    def download_chart(line_id: UUID, test_id: UUID, chart_id: UUID, user: Path = Depends(owner)):
        folder = test_path(user, line_id, test_id) / "charts" / chart_id.hex
        chart = read(folder / "chart.json")
        return FileResponse(folder / "chart.png", media_type="image/png",
                            filename=f"gps-{chart['kind']}-{chart_id.hex[:8]}.png")

    return api
