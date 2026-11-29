"""
[service.py]
비즈니스 로직 및 서비스 레이어 모듈

업데이트 내용:
1. 요일별(월~일) 30분 단위 시간표 데이터 생성 (WeeklyScheduleData)
2. 취미 7개 카테고리(게임, 식사, 운동, 담화, 공부, 술, 문화) 1~5점 선호도 검증 및 처리
3. 사용자 프로필 생성 및 시간표 DB / 프로필 DB 동시 전송
"""

from typing import List, Tuple, Optional, Dict
import uuid
from models import (
    TimeSlot,
    WeeklyScheduleData,
    HobbyPreferenceData,
    UserProfile,
    DAYS_OF_WEEK,
    HOBBY_CATEGORIES
)
from database import BaseScheduleDatabase, BaseUserDatabase


class ScheduleService:
    """
    시간표 생성 및 시간표 관련 연산을 담당하는 서비스 클래스
    """

    @staticmethod
    def generate_default_time_slots() -> List[TimeSlot]:
        """
        [요구사항 1]
        9시부터 18시까지 30분 단위로 a1, b1, a2, b2... 규칙의 슬롯 18개 생성
        """
        slots: List[TimeSlot] = []
        start_hour = 9
        end_hour = 18

        for hour in range(start_hour, end_hour):
            index_num = hour - start_hour + 1  # 1부터 9까지
            
            # 앞 30분 (예: 09:00 ~ 09:30 => a1)
            slot_a_code = f"a{index_num}"
            start_a = f"{hour:02d}:00"
            end_a = f"{hour:02d}:30"
            slots.append(TimeSlot(code=slot_a_code, start_time=start_a, end_time=end_a))

            # 뒤 30분 (예: 09:30 ~ 10:00 => b1)
            slot_b_code = f"b{index_num}"
            start_b = f"{hour:02d}:30"
            end_b = f"{hour + 1:02d}:00"
            slots.append(TimeSlot(code=slot_b_code, start_time=start_b, end_time=end_b))

        return slots

    @classmethod
    def create_weekly_schedule_data(cls, weekly_selected_slots: Dict[str, List[str]]) -> WeeklyScheduleData:
        """
        요일별로 선택된 슬롯 딕셔너리를 받아 WeeklyScheduleData 객체 생성
        예: weekly_selected_slots = {"월": ["a1", "b1"], "화": ["a2"], ...}
        """
        all_slots = cls.generate_default_time_slots()
        # 누락된 요일이 있으면 빈 리스트로 보정
        complete_weekly = {day: weekly_selected_slots.get(day, []) for day in DAYS_OF_WEEK}
        return WeeklyScheduleData(all_slots=all_slots, weekly_selected_slots=complete_weekly)


class ProfileService:
    """
    사용자 프로필 생성, 검증, DB 저장을 총괄하는 서비스 클래스
    """

    def __init__(self, schedule_db: BaseScheduleDatabase, user_db: BaseUserDatabase):
        self.schedule_db = schedule_db
        self.user_db = user_db

    def register_profile(
        self,
        name: str,
        department: str,
        weekly_selected_slots: Dict[str, List[str]],
        hobby_scores: Dict[str, int],
        people_preference: int = 3,
        user_id: Optional[str] = None
    ) -> Tuple[bool, str, Optional[UserProfile]]:
        """
        [통합 프로필 등록 함수]
        - 이름, 학과 기본 인적사항
        - 요일별 시간표 (월~일 각 9시~18시 18개 슬롯)
        - 취미 7개 카테고리별 선호도 (1~5점)
        - 인원 선호도 (1~5점)
        """
        # 1. 기본 인적사항 유효성 검증
        if not name.strip():
            return False, "이름을 입력해주세요.", None
        if not department.strip():
            return False, "학과를 입력해주세요.", None

        # 2. 취미 카테고리별 선호도 검증 (1~5점)
        validated_hobby_scores: Dict[str, int] = {}
        for cat in HOBBY_CATEGORIES:
            score = hobby_scores.get(cat, 3)
            if not (1 <= score <= 5):
                return False, f"'{cat}' 취미 선호도는 1점에서 5점 사이여야 합니다.", None
            validated_hobby_scores[cat] = score

        # 3. 인원 선호도 검증 (1~5점)
        if not (1 <= people_preference <= 5):
            return False, "인원 선호도는 1점에서 5점 사이여야 합니다.", None

        # 4. 고유 사용자 ID 생성
        if not user_id:
            user_id = f"user_{name.strip()}_{uuid.uuid4().hex[:6]}"

        # 5. 데이터 모델 생성
        weekly_schedule = ScheduleService.create_weekly_schedule_data(weekly_selected_slots)
        hobby_pref = HobbyPreferenceData(scores=validated_hobby_scores)

        user_profile = UserProfile(
            user_id=user_id,
            name=name.strip(),
            department=department.strip(),
            weekly_schedule=weekly_schedule,
            hobby_preference=hobby_pref,
            people_preference=people_preference
        )

        # 6. DB 전송
        try:
            # 시간표 데이터베이스로 전송
            self.schedule_db.save_schedule(user_id, weekly_schedule)

            # 사용자 프로필 데이터베이스로 전송
            self.user_db.save_user_profile(user_profile)

            return True, "성공적으로 프로필과 요일별 시간표가 저장되었습니다.", user_profile
        except Exception as e:
            return False, f"데이터베이스 저장 중 오류 발생: {str(e)}", None
