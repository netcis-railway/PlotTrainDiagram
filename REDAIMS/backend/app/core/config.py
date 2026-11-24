from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[3]


class GpsBasemap(BaseModel):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]+$")
    label: str = Field(min_length=1)
    tiles: str
    attribution: str = Field(min_length=1)
    labels: str = ""
    max_zoom: int = Field(default=19, ge=0, le=19)


class Settings(BaseModel):
    ui_language: Literal["auto", "zh-CN", "en"] = "auto"
    solver_log_config: Path = ROOT / "solver_logs.json"
    database: Path = ROOT / "data/rail_data.duckdb"
    source_files: Path | None = None
    staging: Path | None = None
    logs: Path | None = None
    gps_data: Path | None = None
    gps_tiles: str = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
    gps_attribution: str = "© OpenStreetMap contributors"
    gps_basemaps: list[GpsBasemap] = Field(default_factory=list)
    gps_default_basemap: str = "default"
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)


def load_settings(path: Path | None = None) -> Settings:
    path = path or ROOT / "config.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    database = Path(raw.get("storage", {}).get("database", "data/rail_data.duckdb"))
    if not database.is_absolute():
        database = path.parent / database
    paths = {}
    for key in ("source_files", "staging", "logs"):
        value = Path(raw.get("storage", {}).get(key, f"data/{key}"))
        paths[key] = value if value.is_absolute() else path.parent / value
    storage = raw.get("storage", {})
    gps = raw.get("gps", {})
    gps_data = Path(storage.get("gps_data", "data/GPSdata"))
    return Settings(
        ui_language=raw.get("ui", {}).get("language", "auto"),
        database=database,
        gps_data=gps_data if gps_data.is_absolute() else path.parent / gps_data,
        gps_tiles=gps.get("tiles", Settings.model_fields["gps_tiles"].default),
        gps_attribution=gps.get("attribution", Settings.model_fields["gps_attribution"].default),
        gps_basemaps=gps.get("basemaps", []),
        gps_default_basemap=gps.get("default_basemap", "default"),
        **paths,
        **raw.get("server", {}),
    )
