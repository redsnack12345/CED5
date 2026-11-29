"""
[test_service.py]
요일별 시간표 및 취미 7대 카테고리 선호도 단위 테스트
"""

from service import ScheduleService, ProfileService
from database import InMemoryScheduleDatabase, InMemoryUserDatabase, JSONScheduleDatabase, JSONUserDatabase
from models import DAYS_OF_WEEK, HOBBY_CATEGORIES


def test_time_slot_generation():
    print(">>> 1. 30분 단위 기본 슬롯 18개 생성 검증 (a1~b9)")
    slots = ScheduleService.generate_default_time_slots()
    assert len(slots) == 18, f"총 18개 슬롯이어야 합니다. 현재: {len(slots)}"
    assert slots[0].code == "a1" and slots[0].start_time == "09:00" and slots[0].end_time == "09:30"
    assert slots[-1].code == "b9" and slots[-1].start_time == "17:30" and slots[-1].end_time == "18:00"
    print("✅ 슬롯 생성 테스트 통과!")


def test_weekly_profile_registration():
    print("\n>>> 2. 요일별 시간표 및 취미 7대 카테고리 선호도 등록 테스트")
    schedule_db = InMemoryScheduleDatabase()
    user_db = InMemoryUserDatabase()
    service = ProfileService(schedule_db, user_db)

    # 샘플 요일별 시간표
    sample_weekly = {
        "월": ["a1", "b1"],         # 월요일 09:00 ~ 10:00
        "수": ["a2", "b2"],         # 수요일 10:00 ~ 11:00
        "금": ["a9", "b9"],         # 금요일 17:00 ~ 18:00
    }

    # 취미 7대 카테고리별 선호도 점수 (1~5점)
    sample_hobbies = {
        "게임": 5,
        "식사": 4,
        "운동": 2,
        "담화": 4,
        "공부": 3,
        "술": 1,
        "문화": 5
    }

    success, msg, profile = service.register_profile(
        name="테스트유저",
        department="인공지능학과",
        weekly_selected_slots=sample_weekly,
        hobby_scores=sample_hobbies,
        people_preference=4
    )

    assert success is True, f"등록 실패: {msg}"
    assert profile is not None
    assert profile.name == "테스트유저"
    assert profile.department == "인공지능학과"

    # 총 슬롯 수 검증 (월 2개 + 수 2개 + 금 2개 = 6개)
    assert profile.weekly_schedule.total_selected_count == 6

    # 취미 선호도 점수 검증
    for cat in HOBBY_CATEGORIES:
        assert profile.hobby_preference.get_score(cat) == sample_hobbies[cat]

    # DB에 잘 들어갔는지 검증
    saved_schedule = schedule_db.get_schedule(profile.user_id)
    assert saved_schedule is not None
    assert saved_schedule["total_selected_count"] == 6

    saved_user = user_db.get_user_profile(profile.user_id)
    assert saved_user is not None
    assert saved_user.name == "테스트유저"
    assert saved_user.hobby_preference.get_score("게임") == 5

    print("✅ 요일별 시간표 및 취미 선호도 등록/DB 전송 테스트 통과!")


def test_validation():
    print("\n>>> 3. 유효성 검증(Validation) 테스트")
    service = ProfileService(InMemoryScheduleDatabase(), InMemoryUserDatabase())

    # 이름 누락
    ok, msg, _ = service.register_profile("", "컴공", {}, {}, 3)
    assert not ok and "이름" in msg

    # 취미 점수 범위 초과 (0점 또는 6점)
    invalid_hobbies = {"게임": 6, "식사": 3, "운동": 3, "담화": 3, "공부": 3, "술": 3, "문화": 3}
    ok, msg, _ = service.register_profile("철수", "컴공", {}, invalid_hobbies, 3)
    assert not ok and "게임" in msg

    print("✅ 유효성 검증 테스트 통과!")


if __name__ == "__main__":
    test_time_slot_generation()
    test_weekly_profile_registration()
    test_validation()
    print("\n🎉 모든 단위 테스트를 완벽하게 통과했습니다!")
