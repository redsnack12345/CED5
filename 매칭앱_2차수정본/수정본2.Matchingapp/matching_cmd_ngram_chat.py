DAY_ORDER = {day: index for index, day in enumerate(("월", "화", "수", "목", "금", "토", "일"))} #enum

def to_minutes(hhmm): #mm:nn을 자정기준 흐른 시간으로 변경
    hour, minute = map(int, hhmm.split(":"))
    return hour * 60 + minute


def parse_time(text): #시간 입력 예외처리
    parts = text.strip().split(":")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise ValueError("시간은 HH:MM 형식이어야 합니다.")
    hour, minute = map(int, parts)
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("유효한 시간(00:00~23:59)을 입력하십시오.")
    return f"{hour:02d}:{minute:02d}"


def make_ngrams(text, n=2): #n-gram알고리즘-함수(문자를 n개로 분리하여 비교)
    text = text.strip().lower()
    text = "".join(text.split()) #문자의 공백제거, 소문자 변경, 하나로 쭉이음
    if len(text) < n: #n보다 작은 문자는 그대로
        return {text} if text else set()
    return {text[i:i + n] for i in range(len(text) - n + 1)} #연속 n글자씩 잘라 집합(set)에 저장/ 예: "배드민턴", n=2 -> {"배드", "드민", "민턴"}


def ngram_similarity(keyword, candidate, n=2): #n-gram알고리즘-두 문자열의 유사도를 계산
    n = 1 if len("".join(keyword.split())) == 1 else n #n=1인 예외처리
    a = make_ngrams(keyword, n)
    b = make_ngrams(candidate, n)
    if not a or not b: #a,b중 빈 집합 판별
        return 0.0
    common_count = len(a & b) #교집합
    total_count = len(a | b) #합집합
    return common_count / total_count #Jaccard 유사도 = 교집합 크기 / 합집합 크기


def search_rooms(rooms, keyword, user): #n-gram + 활동 선호도 + 인원 선호로 검색
    keyword = keyword.strip().lower()
    if not keyword: #검색어가 빈 예외처리
        return rooms[:]
    ranked = [] # 포함관계/유사도/활동선호/인원선호/매칭방목록 - 순으로 저장
    for room in rooms:
        title = room["title"].lower()
        activity = room["activity"].lower()
        words = title.split()
        similarity = max( #검색어 vs 제목/활동/제목을 잘라만든 문자열 - 높은 유사도값 저장
            ngram_similarity(keyword, text)
            for text in (title, activity, *words)
        )
        included = keyword in title or keyword in activity #대놓고 검색어가 포함되있으면 해당방 포함

        if included or similarity >= 0.25: #0.25는 검색의 정밀도를 결정하는 상수(정확도-0.3, 디버깅용-0.25)
            activity_preference = user["preferences"].get(room["activity"], 0) #사용자 정보에서 선호도 가져옴
            expected_people = room["people"] + 1
            people_difference = abs(expected_people - user["preferred_people"]) #선호인원도 - 작을수록 선호한다고 판단
            ranked.append((included, similarity, activity_preference, people_difference, room))

    ranked.sort(key=lambda x: (not x[0], -x[1], -x[2], x[3], x[4]["id"])) #해당 우선도를 가지고 정렬
    return [room for _, _, _, _, room in ranked]


def filter_by_time(rooms, day, start, end): #매칭방 정렬 - 시간대 입력 후 정렬
    start_minutes = to_minutes(start)
    end_minutes = to_minutes(end)
    return [
        room for room in rooms
        if room["day"] == day
        and to_minutes(room["start"]) < end_minutes
        and start_minutes < to_minutes(room["end"])
    ]


def sort_rooms(rooms, sort_type, user): #매칭방 정렬 - 조건
    if sort_type in ("1", "4"):  # 시간순 / 시간대별 결과
        return sorted(rooms, key=lambda r: (r.get("date", ""), DAY_ORDER[r["day"]], r["start"], r["id"]))
    if sort_type == "2":  # 인원 많은 순
        return sorted(rooms, key=lambda r: (-r["people"], r["id"]))
    if sort_type == "3":  # 사용자 활동 선호도 높은 순
        return sorted(
            rooms,
            key=lambda r: (-user["preferences"].get(r["activity"], 0), r["id"])
        )
    return rooms[:]


