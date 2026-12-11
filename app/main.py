"""SALPIRI Streamlit application entry point."""

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.components.map_workspace import render_map_workspace
from app.data_loader import DataLoadError, load_data
from app.styles import apply_styles
from app.survey_data import (
    SurveyDataError,
    load_biodiversity_service_catalog,
    load_vegetation_observations,
    summarize_survey_areas,
    summarize_vegetation_taxa,
)


st.set_page_config(
    page_title="SALPIRI · 멸종위기종 생태사전",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="collapsed",
)
apply_styles()


@st.cache_data(show_spinner="전국 식생 조사자료를 불러오는 중입니다.")
def load_survey_workspace_data():
    observations = load_vegetation_observations()
    return (
        observations,
        summarize_vegetation_taxa(observations),
        summarize_survey_areas(observations),
        load_biodiversity_service_catalog(),
    )


for key, value in {
    "macro": "all",
    "region": "01",
    "subzone": "01-A",
    "species": "goral",
}.items():
    if key not in st.session_state:
        st.session_state[key] = value
if "macro_filter" not in st.session_state:
    st.session_state["macro_filter"] = st.session_state["macro"]

try:
    datasets = load_data()
    (
        vegetation_observations,
        vegetation_taxa,
        survey_areas,
        biodiversity_catalog,
    ) = load_survey_workspace_data()
except (DataLoadError, SurveyDataError) as exc:
    st.error(f"서비스 데이터를 불러오지 못했습니다. 데이터 파일을 확인해 주세요.\n\n{exc}")
    st.stop()

species = datasets["species"]
regions = datasets["regions_subzones"]

render_map_workspace(
    regions,
    species,
    datasets["province_occurrence"],
    vegetation_observations=vegetation_observations,
    vegetation_taxa=vegetation_taxa,
    survey_areas=survey_areas,
    biodiversity_catalog=biodiversity_catalog,
    datasets=datasets,
)
