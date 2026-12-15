import pytest
import flet as ft

from main import (
    get_forecast_endpoint,
    get_forecast_area_codes,
    get_region_groups,
    get_weather_icon_url,
    make_weather_icon,
    parse_forecast,
)


def test_get_region_groups_resolves_codes_to_offices():
    area_data = {
        "centers": {
            "010300": {
                "name": "関東甲信地方",
                "children": ["130000"],
            }
        },
        "offices": {
            "130000": {
                "name": "東京都",
            }
        },
    }

    assert get_region_groups(area_data) == [
        ("関東甲信地方", [("東京都", "130000")])
    ]


def test_get_region_groups_rejects_missing_office():
    area_data = {
        "centers": {"010300": {"name": "関東甲信地方", "children": ["130000"]}},
        "offices": {},
    }

    with pytest.raises(ValueError, match="130000"):
        get_region_groups(area_data)


def test_parse_forecast_includes_weather_and_precipitation_probability():
    payload = [
        {
            "timeSeries": [
                {
                    "timeDefines": [
                        "2026-12-15T11:00:00+09:00",
                        "2026-12-16T00:00:00+09:00",
                    ],
                    "areas": [
                        {
                            "area": {"name": "東京地方", "code": "130010"},
                            "weatherCodes": ["100", "203"],
                            "weathers": ["晴れ", "くもり　時々　雨"],
                        }
                    ],
                },
                {
                    "timeDefines": [
                        "2026-12-15T12:00:00+09:00",
                        "2026-12-16T00:00:00+09:00",
                    ],
                    "areas": [
                        {
                            "area": {"name": "東京地方", "code": "130010"},
                            "pops": ["10", "40"],
                        }
                    ],
                },
            ]
        }
    ]

    assert parse_forecast(payload) == [
        (
            "東京地方",
            [
                ("12月15日", "100", "晴れ", "降水確率 10%"),
                ("12月16日", "203", "くもり 時々 雨", "降水確率 40%"),
            ],
        )
    ]


def test_parse_forecast_rejects_empty_response():
    with pytest.raises(ValueError, match="予報データがありません"):
        parse_forecast([])


def test_tokachi_uses_combined_forecast_endpoint_and_filters_areas():
    payload = [
        {
            "timeSeries": [
                {
                    "timeDefines": ["2026-12-15T17:00:00+09:00"],
                    "areas": [
                        {
                            "area": {"name": "釧路地方", "code": "014020"},
                            "weatherCodes": ["200"],
                            "weathers": ["くもり"],
                        },
                        {
                            "area": {"name": "十勝地方", "code": "014030"},
                            "weatherCodes": ["100"],
                            "weathers": ["晴れ"],
                        },
                    ],
                }
            ]
        }
    ]

    assert get_forecast_endpoint("014030") == "014100"
    assert get_forecast_endpoint("130000") == "130000"
    assert get_forecast_endpoint("460040") == "460100"
    assert parse_forecast(payload, {"014030"}) == [
        ("十勝地方", [("12月15日", "100", "晴れ", "降水確率 --")])
    ]


def test_parent_region_filters_to_its_jma_forecast_children():
    area_data = {
        "offices": {
            "020000": {
                "name": "青森県",
                "children": ["020010", "020020", "020030"],
            }
        }
    }
    payload = [
        {
            "timeSeries": [
                {
                    "timeDefines": ["2026-12-15T17:00:00+09:00"],
                    "areas": [
                        {
                            "area": {"name": "津軽", "code": "020010"},
                            "weatherCodes": ["200"],
                            "weathers": ["くもり"],
                        },
                        {
                            "area": {"name": "津軽・下北", "code": "020100"},
                            "weatherCodes": ["201"],
                            "weathers": ["くもり　時々　晴れ"],
                        },
                    ],
                }
            ]
        }
    ]

    forecast_area_codes = get_forecast_area_codes(area_data, "020000")
    assert forecast_area_codes == {"020010", "020020", "020030"}
    assert parse_forecast(payload, forecast_area_codes) == [
        ("津軽", [("12月15日", "200", "くもり", "降水確率 --")])
    ]


def test_weather_icon_uses_jma_hosted_svg_for_supported_codes():
    icon = make_weather_icon("100")

    assert get_weather_icon_url("100") == (
        "https://www.jma.go.jp/bosai/forecast/img/100.svg"
    )
    assert isinstance(icon, ft.Image)
    assert icon.src == "https://www.jma.go.jp/bosai/forecast/img/100.svg"


def test_weather_icon_falls_back_when_jma_icon_is_unavailable():
    assert get_weather_icon_url("203") is None
    assert isinstance(make_weather_icon("203"), ft.Icon)
