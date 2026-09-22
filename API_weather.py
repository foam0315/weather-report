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
    else:
        print("-" * 45)
        print(f" [검색 실패]")
        print(f" '{target_location}' 지역을 찾을 수 없습니다.")
        print(" 지역명을 올바르게 입력했는지 다시 확인해 주세요.")
        print("-" * 45)


if __name__ == "__main__":
    main()

