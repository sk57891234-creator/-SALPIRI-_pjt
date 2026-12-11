"""Readers for the supplied national vegetation survey and biodiversity catalog."""

from __future__ import annotations

import json
import struct
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd

PROJECT_DATA_DIR = Path(__file__).resolve().parents[1] / "data"
VEGETATION_DIRECTORY_PATTERN = "국립생태원_제5차전국자연환경조사_식생자료_*"
BIODIVERSITY_CATALOG_PATTERN = "*한반도의 생물다양성 대민서비스 정보_*.csv"

SURVEY_FIELDS = {
    "plot_id": "번호_1",
    "survey_date": "조사일자",
    "community": "군락명",
    "locality": "조사지역",
    "survey_area": "평가단위",
    "map_sheet": "도엽명",
    "map_sheet_code": "도엽번호",
    "vegetation_type": "식생상관",
    "latitude_degree": "위도_도",
    "latitude_minute": "위도_분",
    "latitude_second": "위도_초",
    "longitude_degree": "경도_도",
    "longitude_minute": "경도_분",
    "longitude_second": "경도_초",
    "elevation_m": "해발고도",
    "terrain": "지형",
    "microterrain": "미세지형",
    "aspect": "방위",
    "soil_type": "토양",
    "slope": "경사",
    "conservation_grade": "보전등급",
    "canopy_dominant": "교목우점",
    "subcanopy_dominant": "아교목우점",
    "shrub_dominant": "관목우점",
    "herb_dominant": "초본우점",
    "species_code": "종코드",
    "name_ko": "국명",
    "scientific_name": "학명",
    "stratum": "계층구분",
    "cover": "피도",
    "source_taxon_group": "분류군",
}

CATALOG_COLUMNS = (
    "서식명",
    "출처",
    "내용",
    "분류",
    "다운로드수",
    "등록일시",
    "사용유무",
)


class SurveyDataError(ValueError):
    """Raised when a supplied source file is missing or malformed."""


class _TextContentParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        cleaned = data.strip()
        if cleaned:
            self.parts.append(cleaned)


def _plain_text(value: object) -> str:
    if pd.isna(value):
        return ""
    parser = _TextContentParser()
    parser.feed(str(value))
    return " ".join(parser.parts)


def _read_dbf_header(path: Path) -> tuple[int, int, int, dict[str, tuple[int, int]]]:
    try:
        with path.open("rb") as source:
            header = source.read(32)
            if len(header) != 32:
                raise SurveyDataError(f"DBF 헤더가 잘못되었습니다: {path}")
            record_count = struct.unpack("<I", header[4:8])[0]
            header_length = struct.unpack("<H", header[8:10])[0]
            record_length = struct.unpack("<H", header[10:12])[0]

            fields: dict[str, tuple[int, int]] = {}
            offset = 1
            while source.tell() < header_length:
                descriptor = source.read(32)
                if not descriptor or descriptor[0] == 0x0D:
                    break
                if len(descriptor) != 32:
                    raise SurveyDataError(f"DBF 필드 정의가 잘못되었습니다: {path}")
                name = descriptor[:11].split(b"\0", 1)[0].decode("cp949").strip()
                width = descriptor[16]
                fields[name] = (offset, width)
                offset += width
    except (OSError, UnicodeDecodeError, struct.error) as exc:
        raise SurveyDataError(f"DBF 파일을 읽을 수 없습니다: {path} ({exc})") from exc

    if offset != record_length:
        raise SurveyDataError(f"DBF 레코드 길이가 필드 정의와 다릅니다: {path}")
    return record_count, header_length, record_length, fields


def _decode_dbf_value(record: bytes, field: tuple[int, int]) -> str:
    offset, width = field
    return record[offset : offset + width].decode("cp949").strip()


def _as_float(value: str) -> float | None:
    if not value:
        return None
    try:
        return float(value)
    except ValueError as exc:
        raise SurveyDataError(f"숫자 필드에 잘못된 값이 있습니다: {value}") from exc


def _decimal_degrees(degree: str, minute: str, second: str) -> float | None:
    values = [_as_float(value) for value in (degree, minute, second)]
    if any(value is None for value in values):
        return None
    return values[0] + values[1] / 60 + values[2] / 3600


def _read_survey_dbf(path: Path, year: int) -> list[dict[str, object]]:
    record_count, header_length, record_length, fields = _read_dbf_header(path)
    missing = sorted(set(SURVEY_FIELDS.values()) - set(fields))
    if missing:
        raise SurveyDataError(
            f"{path.name} 필수 조사 필드가 누락되었습니다: {', '.join(missing)}"
        )

    rows: list[dict[str, object]] = []
    try:
        with path.open("rb") as source:
            source.seek(header_length)
            for record_number in range(record_count):
                record = source.read(record_length)
                if len(record) != record_length:
                    raise SurveyDataError(
                        f"{path.name}의 {record_number + 1}번째 레코드가 잘렸습니다."
                    )
                if record[:1] == b"*":
                    continue
                source_fields = {
                    name: _decode_dbf_value(record, field)
                    for name, field in fields.items()
                }
                row = {
                    name: source_fields[source_name]
                    for name, source_name in SURVEY_FIELDS.items()
                }
                row["survey_year"] = year
                row["source_attributes"] = json.dumps(
                    {name: value for name, value in source_fields.items() if value},
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                row["latitude"] = _decimal_degrees(
                    row.pop("latitude_degree"),
                    row.pop("latitude_minute"),
                    row.pop("latitude_second"),
                )
                row["longitude"] = _decimal_degrees(
                    row.pop("longitude_degree"),
                    row.pop("longitude_minute"),
                    row.pop("longitude_second"),
                )
                row["elevation_m"] = _as_float(str(row["elevation_m"]))
                row["slope"] = _as_float(str(row["slope"]))
                code = str(row["species_code"]).strip()
                scientific_name = str(row["scientific_name"]).strip()
                row["taxon_id"] = code or scientific_name
                row["site_id"] = (
                    f"{row['latitude']:.5f}_{row['longitude']:.5f}"
                    if row["latitude"] is not None and row["longitude"] is not None
                    else ""
                )
                rows.append(row)
    except (OSError, UnicodeDecodeError) as exc:
        raise SurveyDataError(f"DBF 레코드를 읽을 수 없습니다: {path} ({exc})") from exc

    return rows


@lru_cache(maxsize=2)
def load_vegetation_observations(
    data_dir: str | Path = PROJECT_DATA_DIR,
) -> pd.DataFrame:
    """Load all available 2019 and 2020 vegetation records from their DBF tables."""
    root = Path(data_dir)
    directories = list(root.glob(VEGETATION_DIRECTORY_PATTERN))
    if len(directories) != 1:
        raise SurveyDataError(
            f"식생 조사자료 폴더를 하나만 찾을 수 있어야 합니다: {root}"
        )

    directory = directories[0]
    all_rows: list[dict[str, object]] = []
    for year in (2019, 2020):
        matches = list(directory.glob(f"{year}년_*식생.dbf"))
        if len(matches) != 1:
            raise SurveyDataError(
                f"{year}년 식생 DBF 파일을 하나만 찾을 수 없습니다: {directory}"
            )
        all_rows.extend(_read_survey_dbf(matches[0], year))

    if not all_rows:
        raise SurveyDataError("식생 조사자료에 읽을 수 있는 레코드가 없습니다.")

    observations = pd.DataFrame(all_rows)
    observations["area_name"] = (
        observations["survey_area"].fillna("").astype(str).str.strip()
    )
    missing_area = observations["area_name"].eq("")
    observations.loc[missing_area, "area_name"] = (
        observations.loc[missing_area, "locality"].fillna("").astype(str).str.strip()
    )
    observations["area_name"] = observations["area_name"].replace(
        "", "미상 조사구역"
    )
    invalid_coordinates = (
        observations["latitude"].isna()
        | observations["longitude"].isna()
        | ~observations["latitude"].between(33, 39)
        | ~observations["longitude"].between(124, 132)
    )
    if invalid_coordinates.any():
        raise SurveyDataError(
            f"유효하지 않은 좌표가 포함되어 있습니다: {int(invalid_coordinates.sum())}건"
        )
    return observations


def summarize_vegetation_taxa(observations: pd.DataFrame) -> pd.DataFrame:
    """Build a searchable taxon list without treating source group labels as taxonomy."""
    records = observations.loc[
        observations["taxon_id"].ne("")
        & observations["name_ko"].fillna("").astype(str).str.strip().ne("")
        & observations["scientific_name"].fillna("").astype(str).str.strip().ne("")
    ]
    if records.empty:
        return pd.DataFrame(
            columns=(
        "taxon_id",
        "species_code",
        "name_ko",
        "scientific_name",
        "observation_count",
        "site_count",
        "survey_years",
            )
        )

    return (
        records.groupby("taxon_id", as_index=False, sort=False)
        .agg(
            species_code=("species_code", "first"),
            name_ko=("name_ko", "first"),
            scientific_name=("scientific_name", "first"),
            observation_count=("taxon_id", "size"),
            site_count=("site_id", "nunique"),
            survey_years=(
        "survey_year",
        lambda values: " · ".join(str(year) for year in sorted(values.unique())),
            ),
        )
        .sort_values(["name_ko", "scientific_name"], kind="stable")
        .reset_index(drop=True)
    )


def summarize_survey_areas(observations: pd.DataFrame) -> pd.DataFrame:
    """Summarize records by the survey's own evaluation-unit names."""
    records = observations.copy()
    records["area_name"] = (
        records["survey_area"].fillna("").astype(str).str.strip()
        .where(records["survey_area"].fillna("").astype(str).str.strip().ne(""))
    )
    records["area_name"] = records["area_name"].fillna(
        records["locality"].fillna("").astype(str).str.strip()
    )
    records["area_name"] = records["area_name"].replace("", "미상 조사구역")

    def first_nonempty(values: pd.Series) -> str:
        return next((str(value).strip() for value in values if str(value).strip()), "")

    def years_label(values: pd.Series) -> str:
        return " · ".join(str(year) for year in sorted(values.unique()))

    summaries = (
        records.groupby("area_name", as_index=False, sort=False)
        .agg(
            record_count=("taxon_id", "size"),
            taxon_count=("taxon_id", lambda values: values[values.ne("")].nunique()),
            site_count=("site_id", "nunique"),
            latitude=("latitude", "median"),
            longitude=("longitude", "median"),
            locality=("locality", first_nonempty),
            survey_years=("survey_year", years_label),
        )
        .sort_values(["record_count", "area_name"], ascending=[False, True], kind="stable")
        .reset_index(drop=True)
    )
    summaries["area_number"] = range(1, len(summaries) + 1)
    return summaries


@lru_cache(maxsize=2)
def load_biodiversity_service_catalog(
    data_dir: str | Path = PROJECT_DATA_DIR,
) -> pd.DataFrame:
    """Load the public-service document catalog without exposing its author ID."""
    root = Path(data_dir)
    matches = list(root.glob(BIODIVERSITY_CATALOG_PATTERN))
    if len(matches) != 1:
        raise SurveyDataError(
            f"생물다양성 대민서비스 CSV 파일을 하나만 찾을 수 없습니다: {root}"
        )
    path = matches[0]
    try:
        catalog = pd.read_csv(path, encoding="cp949", low_memory=False)
    except (OSError, UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
        raise SurveyDataError(f"서비스 자료 CSV를 읽을 수 없습니다: {path} ({exc})") from exc

    missing = [column for column in CATALOG_COLUMNS if column not in catalog.columns]
    if missing:
        raise SurveyDataError(
            f"{path.name} 필수 서비스 필드가 누락되었습니다: {', '.join(missing)}"
        )
    result = catalog.loc[:, CATALOG_COLUMNS].copy()
    result["내용"] = result["내용"].map(_plain_text)
    return result.rename(
        columns={
            "서식명": "자료명",
            "출처": "근거·출처",
            "내용": "자료 설명",
            "분류": "분류 코드",
            "다운로드수": "다운로드 수",
            "등록일시": "등록일",
            "사용유무": "사용 여부",
        }
    )
