"""Loading, validating, joining, and filtering SALPIRI datasets."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

LOGGER = logging.getLogger(__name__)
DATA_DIR = Path(__file__).resolve().parent / "data"

REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "species": (
        "species_id",
        "kind",
        "kind_label",
        "name_ko",
        "name_en",
        "scientific_name",
        "taxonomy",
        "grade",
        "grade_key",
        "iucn",
        "monument",
        "is_gangwon",
        "regions",
        "size_weight",
        "population",
        "diet",
        "breeding",
        "short_desc",
        "ecology",
        "threat",
        "timeline",
        "source",
        "image_path",
    ),
    "regions_subzones": (
        "region_code",
        "macro_region",
        "province",
        "region_title",
        "region_summary",
        "subzone_code",
        "subzone_name",
        "subzone_meta",
        "lat",
        "lon",
        "species_ids",
        "source",
    ),
    "national_taxonomy_stats": (
        "kingdom",
        "taxon_group",
        "species_2023",
        "species_2024",
        "share_pct",
        "endemic_count",
        "endemic_ratio_pct",
    ),
    "endangered_taxon_stats": (
        "taxon_group",
        "designated_g1",
        "designated_g2",
        "designated_total",
        "surveyed_total",
        "detected_g1",
        "detected_g2",
        "detected_total",
    ),
    "province_occurrence": (
        "province",
        "total_count",
        "mammals",
        "birds",
        "amphibians",
        "reptiles",
        "fish",
        "invertebrates",
        "insects",
        "plants",
        "seaweeds",
        "fungi",
    ),
    "gangwon_protected_areas": (
        "municipality",
        "total_area_km2",
        "core_area_km2",
        "buffer_area_km2",
        "source_page",
    ),
    "gangwon_conservation_institutions": (
        "institution",
        "province",
        "designated_count",
        "designation_date",
        "designated_species",
        "source_page",
    ),
    "endangered_species_trend": (
        "year",
        "designated_total",
        "source_page",
    ),
    "endangered_species_appendix": (
        "grade",
        "name_ko",
        "scientific_name",
        "source_page",
        "source_page",
    ),
}

CSV_FILES = {
    "species": "species.csv",
    "regions_subzones": "regions_subzones.csv",
    "national_taxonomy_stats": "national_taxonomy_stats.csv",
    "endangered_taxon_stats": "endangered_taxon_stats.csv",
    "province_occurrence": "province_occurrence.csv",
    "endangered_species_trend": "endangered_species_trend.csv",
    "endangered_species_appendix": "endangered_species_appendix.csv",
    "gangwon_protected_areas": "gangwon_protected_areas.csv",
    "gangwon_conservation_institutions": "gangwon_conservation_institutions.csv",
}

NUMERIC_COLUMNS: dict[str, tuple[str, ...]] = {
    "regions_subzones": ("lat", "lon"),
    "national_taxonomy_stats": (
        "species_2023",
        "species_2024",
        "share_pct",
        "endemic_count",
        "endemic_ratio_pct",
    ),
    "endangered_taxon_stats": (
        "designated_g1",
        "designated_g2",
        "designated_total",
        "surveyed_total",
        "detected_g1",
        "detected_g2",
        "detected_total",
    ),
    "province_occurrence": (
        "total_count",
        "mammals",
        "birds",
        "amphibians",
        "reptiles",
        "fish",
        "invertebrates",
        "insects",
        "plants",
        "seaweeds",
        "fungi",
    ),
    "gangwon_protected_areas": (
        "total_area_km2",
        "core_area_km2",
        "buffer_area_km2",
        "source_page",
    ),
    "gangwon_conservation_institutions": (
        "designated_count",
        "source_page",
    ),
    "endangered_species_trend": (
        "year",
        "designated_total",
        "source_page",
    ),
}

TAXON_COLUMNS = (
    "mammals",
    "birds",
    "amphibians",
    "reptiles",
    "fish",
    "invertebrates",
    "insects",
    "plants",
    "seaweeds",
    "fungi",
)


class DataLoadError(ValueError):
    """Raised when a required dataset is missing or fails validation."""


def load_data(data_dir: str | Path = DATA_DIR) -> dict[str, pd.DataFrame]:
    """Load and validate every required CSV dataset from ``data_dir``."""
    directory = Path(data_dir)
    datasets: dict[str, pd.DataFrame] = {}

    for dataset_name, filename in CSV_FILES.items():
        path = directory / filename
        if not path.is_file():
            raise DataLoadError(f"필수 데이터 파일을 찾을 수 없습니다: {path}")

        try:
            frame = pd.read_csv(path, encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
            raise DataLoadError(f"데이터 파일을 읽을 수 없습니다: {path} ({exc})") from exc

        missing = [column for column in REQUIRED_COLUMNS[dataset_name] if column not in frame.columns]
        if missing:
            raise DataLoadError(
                f"{filename} 필수 컬럼이 누락되었습니다: {', '.join(missing)}"
            )
        if frame.empty:
            raise DataLoadError(f"데이터 파일에 행이 없습니다: {path}")

        for column in NUMERIC_COLUMNS.get(dataset_name, ()):
            try:
                frame[column] = pd.to_numeric(frame[column], errors="raise")
            except (TypeError, ValueError) as exc:
                raise DataLoadError(
                    f"{filename}의 {column} 컬럼에 숫자가 아닌 값이 있습니다."
                ) from exc

        for column in ("region_code", "subzone_code"):
            if column in frame.columns:
                frame[column] = frame[column].astype("string").str.strip()
                if column == "region_code":
                    frame[column] = frame[column].str.zfill(2)

        if dataset_name == "species":
            normalized = frame["is_gangwon"].astype("string").str.strip().str.lower()
            invalid = ~normalized.isin(("true", "false"))
            if invalid.any():
                raise DataLoadError("species.csv의 is_gangwon 값은 true 또는 false여야 합니다.")
            frame["is_gangwon"] = normalized.eq("true")

        datasets[dataset_name] = frame

    return datasets


def _parse_species_ids(value: object) -> list[str]:
    if pd.isna(value):
        return []
    return [item.strip() for item in str(value).replace(",", ";").split(";") if item.strip()]


def join_subzone_species(
    regions: pd.DataFrame,
    species: pd.DataFrame,
    subzone_code: str,
) -> pd.DataFrame:
    """Return species mapped to a subzone, warning and skipping unknown IDs."""
    region_columns = [column for column in regions.columns if column != "species_ids"]
    region_column_names = {
        column: f"region_{column}" if column in species.columns else column
        for column in region_columns
    }
    output_columns = list(species.columns) + [
        region_column_names[column]
        for column in region_columns
        if region_column_names[column] not in species.columns
    ]
    code = str(subzone_code or "").strip()
    if not code or "subzone_code" not in regions or "species_ids" not in regions:
        return pd.DataFrame(columns=output_columns)
    if "species_id" not in species:
        raise DataLoadError("species 데이터에 species_id 컬럼이 없습니다.")

    species_by_id = species.drop_duplicates("species_id").set_index("species_id", drop=False)
    joined: list[dict[str, object]] = []
    subzones = regions.loc[regions["subzone_code"].astype("string").str.strip().eq(code)]
    for _, subzone in subzones.iterrows():
        for species_id in _parse_species_ids(subzone["species_ids"]):
            if species_id not in species_by_id.index:
                LOGGER.warning(
                    "구역 %s에 매핑된 species_id '%s'를 species.csv에서 찾을 수 없습니다.",
                    code,
                    species_id,
                )
                continue
            row = species_by_id.loc[species_id].to_dict()
            row.update(
                {
                    region_column_names[column]: subzone[column]
                    for column in region_columns
                }
            )
            joined.append(row)

    return pd.DataFrame(joined, columns=output_columns)


def calculate_missing_species(endangered_stats: pd.DataFrame) -> pd.DataFrame:
    """Add the designated-minus-detected count to each taxon row."""
    required = ("designated_total", "detected_total")
    if any(column not in endangered_stats.columns for column in required):
        raise DataLoadError("미출현 집계에 필요한 designated_total/detected_total 컬럼이 없습니다.")

    result = endangered_stats.copy()
    result["missing_count"] = (
        pd.to_numeric(result["designated_total"], errors="raise")
        - pd.to_numeric(result["detected_total"], errors="raise")
    )
    return result


def summarize_province_taxa(provinces: pd.DataFrame) -> pd.DataFrame:
    """Add each province's two most frequent taxon groups, with stable tie order."""
    required = ("province", "total_count", *TAXON_COLUMNS)
    missing = [column for column in required if column not in provinces.columns]
    if missing:
        raise DataLoadError(f"시·도 집계 필수 컬럼이 누락되었습니다: {', '.join(missing)}")

    summaries = []
    for _, province in provinces.iterrows():
        counts = [
            (taxon, int(pd.to_numeric(province[taxon], errors="raise")))
            for taxon in TAXON_COLUMNS
        ]
        top = sorted(counts, key=lambda item: (-item[1], TAXON_COLUMNS.index(item[0])))[:2]
        summaries.append(
            {
                "province": province["province"],
                "total_count": int(pd.to_numeric(province["total_count"], errors="raise")),
                "top_taxon_1": top[0][0],
                "top_taxon_1_count": top[0][1],
                "top_taxon_2": top[1][0],
                "top_taxon_2_count": top[1][1],
            }
        )
    return pd.DataFrame(summaries)


def filter_species(
    species: pd.DataFrame,
    query: str | None = None,
    *,
    kind: str | None = None,
    grade: str | None = None,
    region_code: str | None = None,
    gangwon_only: bool = False,
) -> pd.DataFrame:
    """Apply case-insensitive name/scientific-name/region search and AND filters."""
    required = ("name_ko", "name_en", "scientific_name", "regions", "kind", "grade", "grade_key")
    missing = [column for column in required if column not in species.columns]
    if missing:
        raise DataLoadError(f"도감 검색 필수 컬럼이 누락되었습니다: {', '.join(missing)}")

    mask = pd.Series(True, index=species.index)
    normalized_query = str(query or "").strip().casefold()
    if normalized_query:
        searchable = (
            species["name_ko"].fillna("").astype(str)
            + "\n"
            + species["name_en"].fillna("").astype(str)
            + "\n"
            + species["scientific_name"].fillna("").astype(str)
            + "\n"
            + species["regions"].fillna("").astype(str)
        ).str.casefold()
        mask &= searchable.str.contains(normalized_query, regex=False)

    if kind:
        normalized_kind = kind.strip().casefold()
        if normalized_kind not in ("animal", "plant"):
            raise ValueError("kind는 'animal' 또는 'plant'여야 합니다.")
        mask &= species["kind"].fillna("").astype(str).str.casefold().eq(normalized_kind)

    if grade:
        normalized_grade = grade.strip().casefold()
        if normalized_grade in ("grade1", "멸종위기 i급".casefold(), "i"):
            mask &= species["grade_key"].fillna("").astype(str).str.casefold().eq("grade1")
        elif normalized_grade in ("grade2", "멸종위기 ii급".casefold(), "ii"):
            mask &= species["grade_key"].fillna("").astype(str).str.casefold().eq("grade2")
        else:
            raise ValueError("grade는 grade1 또는 grade2여야 합니다.")

    if region_code:
        normalized_region = region_code.strip().casefold()
        if normalized_region:
            mask &= species["regions"].fillna("").astype(str).str.casefold().str.contains(
                normalized_region, regex=False
            )

    if gangwon_only:
        if "is_gangwon" not in species.columns:
            raise DataLoadError("강원 필터에 필요한 is_gangwon 컬럼이 없습니다.")
        gangwon = species["is_gangwon"]
        if gangwon.dtype != bool:
            gangwon = gangwon.astype("string").str.strip().str.lower().eq("true")
        mask &= gangwon.fillna(False)

    return species.loc[mask].copy()


def resolve_image_path(
    image_path: str | Path | None,
    base_dir: str | Path | None = None,
) -> Path | None:
    """Return an existing local image path, or ``None`` for absent images."""
    if image_path is None or pd.isna(image_path) or not str(image_path).strip():
        return None

    candidate = Path(image_path)
    if not candidate.is_absolute():
        candidate = Path(base_dir) / candidate if base_dir is not None else DATA_DIR.parent / candidate
    return candidate if candidate.is_file() else None
