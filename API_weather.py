import json
import os
from datetime import datetime
import requests


def search_location(query: str):
    """
    Open-Meteo Geocoding API를 사용하여 입력받은 지역명의 위도와 경도를 검색합니다.
    한국 지명의 특성(예: '서울' -> '서울특별시', '천안' -> '천안시') 및 한국(KR) 우선 검색 로직을 적용합니다.
    """
    url = "https://geocoding-api.open-meteo.com/v1/search"
    clean_query = query.strip()

    # 한국 주요 지역 약칭 및 별칭 매핑
    aliases = {
        "서울": ["서울특별시", "Seoul"],
        "천안": ["천안시", "Cheonan"],
        "부산": ["부산광역시", "Busan"],
        "대구": ["대구광역시", "Daegu"],
        "인천": ["인천광역시", "Incheon"],
        "광주": ["광주광역시", "Gwangju"],
        "대전": ["대전광역시", "Daejeon"],
        "울산": ["울산광역시", "Ulsan"],
        "세종": ["세종특별자치시", "Sejong"],
        "제주": ["제주시", "제주특별자치도", "Jeju"],
        "수원": ["수원시", "Suwon"],
        "성남": ["성남시", "Seongnam"],
        "고양": ["고양시", "Goyang"],
        "용인": ["용인시", "Yongin"],
        "청주": ["청주시", "Cheongju"],
        "전주": ["전주시", "Jeonju"],
        "포항": ["포항시", "Pohang"],
        "창원": ["창원시", "Changwon"],
    }

    # 검색 후보 키워드 목록 구성
    candidate_queries = []
    if clean_query in aliases:
        candidate_queries.extend(aliases[clean_query])
    candidate_queries.append(clean_query)

    # 지명 접미사가 없는 경우 접미사('시', '군', '구')를 붙인 형태도 후보군에 추가
    if not clean_query.endswith(("시", "군", "구", "도", "읍", "면")):
        candidate_queries.append(clean_query + "시")
        candidate_queries.append(clean_query + "군")
        candidate_queries.append(clean_query + "구")

    # 중복 제거 (순서 보장)
    seen = set()
    unique_candidates = []
    for c in candidate_queries:
        if c not in seen:
            seen.add(c)
            unique_candidates.append(c)

    first_fallback_result = None

    for candidate in unique_candidates:
        params = {
            "name": candidate,
            "count": 10,
            "language": "ko",
            "format": "json"
        }
        try:
            response = requests.get(url, params=params, timeout=5)
            response.raise_for_status()
            data = response.json()
            results = data.get("results", [])

            if not results:
                continue

            # 대한민국(KR) 결과 우선 탐색
            for item in results:
                if item.get("country_code") == "KR":
                    return item

            # 대한민국 결과가 없을 경우 첫 번째 결과를 백업으로 저장
            if first_fallback_result is None and results:
                first_fallback_result = results[0]

        except requests.RequestException:
            # 네트워크 오류 시 다음 후보 계속 진행
            continue

    return first_fallback_result


def get_weather_forecast(latitude: float, longitude: float):
    """
    Open-Meteo Weather Forecast API를 호출하여 한국 시간 기준 오늘부터 3일간의 날씨 데이터를 조회합니다.
    - 시간별: 기온(temperature_2m), 날씨 코드(weather_code), 강수확률(precipitation_probability), 습도(relative_humidity_2m), 풍속(wind_speed_10m)
    - 일별: 최고 기온(temperature_2m_max), 최저 기온(temperature_2m_min)
    - 풍속 단위: m/s (wind_speed_unit='ms')
    - 타임존: 한국 시간 (Asia/Seoul)
    - 기간: 오늘부터 3일간 (forecast_days=3)
    """
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "temperature_2m,weather_code,precipitation_probability,relative_humidity_2m,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min",
        "wind_speed_unit": "ms",
        "timezone": "Asia/Seoul",
        "forecast_days": 3
    }

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        print("3일간 날씨 데이터를 가져왔습니다")
        return data
    except requests.RequestException as e:
        print(f"[날씨 데이터 조회 실패] 네트워크 오류: {e}")
        return None


# WMO 날씨 해석 코드(Weather interpretation codes) 한글 매핑
WMO_WEATHER_CODES = {
    0: "맑음",
    1: "대체로 맑음",
    2: "구름 조금",
    3: "흐림",
    45: "안개",
    48: "서리 안개",
    51: "약한 이슬비",
    53: "보통 이슬비",
    55: "강한 이슬비",
    56: "약한 어는 이슬비",
    57: "강한 어는 이슬비",
    61: "약한 비",
    63: "보통 비",
    65: "강한 비",
    66: "약한 어는 비",
    67: "강한 어는 비",
    71: "약한 눈",
    73: "보통 눈",
    75: "강한 눈",
    77: "싸락눈",
    80: "약한 소나기",
    81: "보통 소나기",
    82: "강한 소나기",
    85: "약한 눈 소나기",
    86: "강한 눈 소나기",
    95: "뇌우",
    96: "뇌우 및 약한 우박",
    99: "뇌우 및 강한 우박",
}


def get_weather_desc(code: int) -> str:
    """WMO 날씨 코드를 한글 설명으로 변환합니다."""
    return WMO_WEATHER_CODES.get(code, f"기타 ({code})")


def display_weather_report(location_desc: str, weather_data: dict):
    """
    Open-Meteo 날씨 데이터를 화면에 보기 좋게 출력합니다.
    - 오늘 / 내일 / 모레 날짜 구분
    - 날짜별 최저 / 최고 기온
    - 한국 시간 기준 오전 6시, 오후 3시 예보 (날씨, 기온, 강수확률, 습도, 풍속)
    - 데이터 출처 표기
    """
    daily = weather_data.get("daily", {})
    hourly = weather_data.get("hourly", {})

    daily_times = daily.get("time", [])
    max_temps = daily.get("temperature_2m_max", [])
    min_temps = daily.get("temperature_2m_min", [])

    hourly_times = hourly.get("time", [])
    hourly_temps = hourly.get("temperature_2m", [])
    hourly_codes = hourly.get("weather_code", [])
    hourly_precip = hourly.get("precipitation_probability", [])
    hourly_humidity = hourly.get("relative_humidity_2m", [])
    hourly_wind = hourly.get("wind_speed_10m", [])

    labels = ["오늘", "내일", "모레"]

    print("\n" + "=" * 62)
    print(f"       [{location_desc}] 3일간 날씨 예보 리포트")
    print("=" * 62)

    for i, date_str in enumerate(daily_times[:3]):
        day_label = labels[i] if i < len(labels) else f"D+{i}"
        min_temp = min_temps[i] if i < len(min_temps) and min_temps[i] is not None else "-"
        max_temp = max_temps[i] if i < len(max_temps) and max_temps[i] is not None else "-"

        print(f"\n[ {day_label} ({date_str}) ]")
        print(f"  * 일별 기온: 최저 {min_temp}°C  /  최고 {max_temp}°C")
        print("  " + "-" * 56)

        # 한국 시간 기준 오전 6시, 오후 3시 예보 추출
        time_targets = [("06:00", "오전 06:00"), ("15:00", "오후 15:00")]
        for hour_str, hour_label in time_targets:
            target_time = f"{date_str}T{hour_str}"
            if target_time in hourly_times:
                idx = hourly_times.index(target_time)
                temp = hourly_temps[idx] if idx < len(hourly_temps) else "-"
                code = hourly_codes[idx] if idx < len(hourly_codes) else None
                precip = hourly_precip[idx] if idx < len(hourly_precip) and hourly_precip[idx] is not None else 0
                humidity = hourly_humidity[idx] if idx < len(hourly_humidity) else "-"
                wind = hourly_wind[idx] if idx < len(hourly_wind) else "-"

                weather_korean = get_weather_desc(code) if code is not None else "정보 없음"

                print(f"  - {hour_label} 예보:")
                print(f"    날씨: {weather_korean} | 기온: {temp}°C | 강수확률: {precip}% | 습도: {humidity}% | 풍속: {wind} m/s")
            else:
                print(f"  - {hour_label} 예보: 해당 시간 데이터가 없습니다.")

    print("\n" + "=" * 62)
    print("  * 데이터 출처: Open-Meteo (https://open-meteo.com)")
    print("=" * 62 + "\n")


def save_weather_to_json(location_desc: str, location_name: str, weather_data: dict) -> str:
    """
    화면에 출력된 지역 및 날짜별 날씨 정보를 JSON 파일로 저장합니다.
    - 저장 위치: 프로그램 파일과 같은 폴더
    - 파일명: weather_{지역명}_{저장시각}.json
    - 인코딩: UTF-8, ensure_ascii=False
    """
    daily = weather_data.get("daily", {})
    hourly = weather_data.get("hourly", {})

    daily_times = daily.get("time", [])
    max_temps = daily.get("temperature_2m_max", [])
    min_temps = daily.get("temperature_2m_min", [])

    hourly_times = hourly.get("time", [])
    hourly_temps = hourly.get("temperature_2m", [])
    hourly_codes = hourly.get("weather_code", [])
    hourly_precip = hourly.get("precipitation_probability", [])
    hourly_humidity = hourly.get("relative_humidity_2m", [])
    hourly_wind = hourly.get("wind_speed_10m", [])

    labels = ["오늘", "내일", "모레"]
    forecast_list = []

    for i, date_str in enumerate(daily_times[:3]):
        day_label = labels[i] if i < len(labels) else f"D+{i}"
        min_temp = min_temps[i] if i < len(min_temps) and min_temps[i] is not None else None
        max_temp = max_temps[i] if i < len(max_temps) and max_temps[i] is not None else None

        hourly_list = []
        time_targets = [("06:00", "오전 06:00"), ("15:00", "오후 15:00")]
        for hour_str, hour_label in time_targets:
            target_time = f"{date_str}T{hour_str}"
            if target_time in hourly_times:
                idx = hourly_times.index(target_time)
                code = hourly_codes[idx] if idx < len(hourly_codes) else None
                hourly_list.append({
                    "time": hour_label,
                    "datetime": target_time,
                    "weather": get_weather_desc(code) if code is not None else "정보 없음",
                    "temperature": hourly_temps[idx] if idx < len(hourly_temps) else None,
                    "precipitation_probability": hourly_precip[idx] if idx < len(hourly_precip) and hourly_precip[idx] is not None else 0,
                    "humidity": hourly_humidity[idx] if idx < len(hourly_humidity) else None,
                    "wind_speed": hourly_wind[idx] if idx < len(hourly_wind) else None,
                })

        forecast_list.append({
            "day": day_label,
            "date": date_str,
            "temperature_min": min_temp,
            "temperature_max": max_temp,
            "hourly_forecasts": hourly_list
        })

    now = datetime.now()
    saved_time_str = now.strftime("%Y%m%d_%H%M%S")

    data_to_save = {
        "location": location_desc,
        "saved_at": now.strftime("%Y-%m-%d %H:%M:%S"),
        "forecast_days": forecast_list,
        "source": "Open-Meteo (https://open-meteo.com)"
    }

    # 파일명 생성: weather_지역명_저장시각.json (특수문자 제외)
    safe_location = "".join(c for c in location_name if c not in r'\/:*?"<>|').strip() or "weather"
    filename = f"weather_{safe_location}_{saved_time_str}.json"

    current_dir = os.path.dirname(os.path.abspath(__file__))
    file_path = os.path.join(current_dir, filename)

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data_to_save, f, ensure_ascii=False, indent=2)

    return file_path


def main():
    print("=" * 45)
    print("      Open-Meteo 지역 검색 및 날씨 조회      ")
    print("=" * 45)

    user_input = input("검색할 지역명을 입력하세요 (기본값: 서울): ").strip()

    if not user_input:
        target_location = "서울"
        print("-> 입력값이 없어 기본값인 '서울'로 검색합니다.\n")
    else:
        target_location = user_input
        print(f"-> '{target_location}'(으)로 검색합니다.\n")

    result = search_location(target_location)

    if result:
        name = result.get("name", target_location)
        country = result.get("country", "")
        country_code = result.get("country_code", "")
        admin1 = result.get("admin1", "")
        latitude = result.get("latitude")
        longitude = result.get("longitude")

        # 지역 상세 주소 표시 조합
        location_desc_parts = [part for part in [country, admin1, name] if part]
        location_desc = " > ".join(location_desc_parts) if location_desc_parts else name

        print("-" * 45)
        print(" [검색 성공]")
        print(f" - 위치 정보: {location_desc}")
        if country_code:
            print(f" - 국가 코드: {country_code}")
        print(f" - 위도 (Latitude) : {latitude}")
        print(f" - 경도 (Longitude): {longitude}")
        print("-" * 45)

        # 3일간 날씨 데이터 호출
        weather_data = get_weather_forecast(latitude, longitude)
        if weather_data:
            display_weather_report(location_desc, weather_data)

            # JSON 파일 저장 여부 질문
            save_choice = input("날씨 정보를 JSON 파일로 저장하시겠습니까? (y/n): ").strip().lower()
            if save_choice == "y":
                saved_path = save_weather_to_json(location_desc, target_location, weather_data)
                print(f"-> 날씨 정보가 JSON 파일로 저장되었습니다: {saved_path}")
            else:
                print("저장하지 않고 프로그램을 종료합니다.")
    else:
        print("-" * 45)
        print(f" [검색 실패]")
        print(f" '{target_location}' 지역을 찾을 수 없습니다.")
        print(" 지역명을 올바르게 입력했는지 다시 확인해 주세요.")
        print("-" * 45)


if __name__ == "__main__":
    main()

