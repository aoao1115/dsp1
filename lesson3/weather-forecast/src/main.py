import asyncio
from datetime import date
from typing import Any

import flet as ft
import requests

AREA_URL = "https://www.jma.go.jp/bosai/common/const/area.json"
FORECAST_URL = "https://www.jma.go.jp/bosai/forecast/data/forecast/{area_code}.json"
WEATHER_ICON_URL = "https://www.jma.go.jp/bosai/forecast/img/{weather_code}.svg"
FORECAST_ENDPOINT_BY_AREA = {
    "014030": "014100",
    "460040": "460100",
}
WEATHER_ICON_CODES = frozenset(
    {
        "100", "101", "102", "104", "110", "112", "115",
        "200", "201", "202", "204", "210", "212", "215",
        "300", "301", "302", "303", "308", "311", "313", "314",
        "400", "401", "402", "403", "406", "411", "413", "414",
    }
)


def get_weather_icon_url(weather_code: str) -> str | None:
    if weather_code not in WEATHER_ICON_CODES:
        return None
    return WEATHER_ICON_URL.format(weather_code=weather_code)


def make_weather_icon(weather_code: str) -> ft.Control:
    icon_url = get_weather_icon_url(weather_code)
    if icon_url is None:
        return ft.Icon(ft.Icons.CLOUD, size=40)
    return ft.Image(
        src=icon_url,
        width=64,
        height=64,
        fit=ft.BoxFit.CONTAIN,
    )


def fetch_json(url: str) -> Any:
    response = requests.get(url, timeout=15)
    response.raise_for_status()
    return response.json()


def get_forecast_endpoint(area_code: str) -> str:
    return FORECAST_ENDPOINT_BY_AREA.get(area_code, area_code)


def get_forecast_area_codes(data: dict[str, Any], area_code: str) -> set[str]:
    offices = data.get("offices")
    if not isinstance(offices, dict):
        raise ValueError("地域データの形式が正しくありません。")

    office = offices.get(area_code)
    if not isinstance(office, dict):
        raise ValueError(f"地域コード {area_code} の情報が見つかりません。")

    children = office.get("children")
    if not isinstance(children, list) or not children or not all(
        isinstance(code, str) for code in children
    ):
        raise ValueError(f"地域コード {area_code} の予報対象が正しくありません。")
    return set(children)


def get_region_groups(data: dict[str, Any]) -> list[tuple[str, list[tuple[str, str]]]]:
    centers = data.get("centers")
    offices = data.get("offices")
    if not isinstance(centers, dict) or not isinstance(offices, dict):
        raise ValueError("地域データの形式が正しくありません。")

    groups = []
    for center in centers.values():
        if not isinstance(center, dict) or not isinstance(center.get("children"), list):
            raise ValueError("地域データの形式が正しくありません。")

        regions = []
        for code in center["children"]:
            office = offices.get(code)
            if not isinstance(office, dict) or not isinstance(office.get("name"), str):
                raise ValueError(f"地域コード {code} の情報が見つかりません。")
            regions.append((office["name"], code))
        groups.append((center["name"], regions))
    return groups


def parse_forecast(
    payload: Any,
    area_codes: set[str] | None = None,
) -> list[tuple[str, list[tuple[str, str, str, str]]]]:
    if not isinstance(payload, list) or not payload:
        raise ValueError("予報データがありません。")

    time_series = payload[0].get("timeSeries")
    if not isinstance(time_series, list):
        raise ValueError("予報データの形式が正しくありません。")

    weather_series = next(
        (
            series
            for series in time_series
            if isinstance(series, dict)
            and isinstance(series.get("areas"), list)
            and series["areas"]
            and isinstance(series["areas"][0], dict)
            and "weathers" in series["areas"][0]
        ),
        None,
    )
    if weather_series is None:
        raise ValueError("天気予報を取得できませんでした。")

    times = weather_series.get("timeDefines", [])
    weather_areas = weather_series["areas"]
    if not isinstance(times, list):
        raise ValueError("予報時刻の形式が正しくありません。")

    precipitation_series = next(
        (
            series
            for series in time_series
            if isinstance(series, dict)
            and isinstance(series.get("areas"), list)
            and series["areas"]
            and isinstance(series["areas"][0], dict)
            and "pops" in series["areas"][0]
        ),
        None,
    )
    precipitation_by_code = {}
    if precipitation_series is not None:
        precipitation_by_code = {
            area.get("area", {}).get("code"): area.get("pops", [])
            for area in precipitation_series["areas"]
            if isinstance(area, dict) and isinstance(area.get("area"), dict)
        }

    forecasts = []
    for area in weather_areas:
        if not isinstance(area, dict) or not isinstance(area.get("area"), dict):
            continue
        area_info = area["area"]
        area_name = area_info.get("name", "地域")
        code = area_info.get("code")
        if area_codes is not None and code not in area_codes:
            continue
        weathers = area.get("weathers", [])
        weather_codes = area.get("weatherCodes", [])
        pops = precipitation_by_code.get(code, [])
        daily_forecasts = []
        for index, timestamp in enumerate(times):
            if index >= len(weathers):
                continue
            day = date.fromisoformat(timestamp[:10])
            weather_code = (
                str(weather_codes[index])
                if index < len(weather_codes)
                else ""
            )
            weather = str(weathers[index]).replace("　", " ").strip()
            pop = pops[index] if index < len(pops) else ""
            precipitation = f"降水確率 {pop}%" if pop else "降水確率 --"
            daily_forecasts.append(
                (f"{day.month}月{day.day}日", weather_code, weather, precipitation)
            )
        forecasts.append((area_name, daily_forecasts))
    if area_codes is not None and not forecasts:
        raise ValueError("選択した地域の予報が見つかりません。")
    return forecasts


async def main(page: ft.Page):
    page.title = "気象庁 天気予報"
    page.padding = 20

    area_list = ft.Column(
        controls=[ft.Text("地域一覧を読み込み中...")],
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
    forecast_panel = ft.Column(
        controls=[ft.Text("左の一覧から地域を選択してください。")],
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
    selected_region = ft.Text("地域を選択してください", size=18)

    async def load_forecast(
        area_code: str,
        area_name: str,
        forecast_area_codes: set[str],
    ):
        selected_region.value = f"{area_name} の天気予報"
        forecast_panel.controls = [ft.Text("予報を読み込み中...")]
        page.update()
        try:
            payload = await asyncio.to_thread(
                fetch_json,
                FORECAST_URL.format(area_code=get_forecast_endpoint(area_code)),
            )
            forecasts = parse_forecast(payload, forecast_area_codes)
        except (requests.RequestException, ValueError, TypeError, KeyError) as error:
            forecast_panel.controls = [
                ft.Text(f"予報を取得できませんでした: {error}")
            ]
        else:
            forecast_panel.controls = [
                ft.Card(
                    content=ft.Container(
                        content=ft.Column(
                            controls=[
                                ft.Text(
                                    name,
                                    size=18,
                                    weight=ft.FontWeight.BOLD,
                                ),
                                *[
                                    ft.Row(
                                        controls=[
                                            make_weather_icon(weather_code),
                                            ft.Column(
                                                controls=[
                                                    ft.Text(
                                                        day,
                                                        weight=ft.FontWeight.BOLD,
                                                    ),
                                                    ft.Text(weather),
                                                    ft.Text(
                                                        precipitation,
                                                        size=12,
                                                    ),
                                                ],
                                                spacing=2,
                                                expand=True,
                                            ),
                                        ],
                                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    )
                                    for day, weather_code, weather, precipitation in days
                                ],
                            ],
                            spacing=4,
                        ),
                        padding=12,
                    )
                )
                for name, days in forecasts
            ]
            if not forecast_panel.controls:
                forecast_panel.controls = [ft.Text("表示できる予報がありません。")]
        page.update()

    def make_region_handler(
        area_code: str,
        area_name: str,
        forecast_area_codes: set[str],
    ):
        async def on_click(_):
            await load_forecast(area_code, area_name, forecast_area_codes)

        return on_click

    page.add(
        ft.Text("天気予報", size=30, weight=ft.FontWeight.BOLD),
        ft.Text("気象庁のデータから地域別の予報を表示します。"),
        ft.ResponsiveRow(
            expand=True,
            controls=[
                ft.Container(
                    col={"sm": 12, "md": 4},
                    content=ft.Column(
                        controls=[
                            ft.Text("地域一覧", size=20, weight=ft.FontWeight.BOLD),
                            area_list,
                        ],
                        expand=True,
                    ),
                    height=650,
                ),
                ft.Container(
                    col={"sm": 12, "md": 8},
                    content=ft.Column(
                        controls=[
                            selected_region,
                            forecast_panel,
                        ],
                        expand=True,
                    ),
                    height=650,
                ),
            ],
        ),
    )

    try:
        area_data = await asyncio.to_thread(fetch_json, AREA_URL)
        groups = get_region_groups(area_data)
    except (requests.RequestException, ValueError, TypeError, KeyError) as error:
        area_list.controls = [ft.Text(f"地域一覧を取得できませんでした: {error}")]
    else:
        area_list.controls = [
            ft.ExpansionTile(
                title=ft.Text(center_name),
                controls=[
                    ft.ListTile(
                        title=ft.Text(name),
                        subtitle=ft.Text(f"地域コード: {code}"),
                        on_click=make_region_handler(
                            code,
                            name,
                            get_forecast_area_codes(area_data, code),
                        ),
                    )
                    for name, code in regions
                ],
            )
            for center_name, regions in groups
        ]
    page.update()


if __name__ == "__main__":
    ft.run(main)
