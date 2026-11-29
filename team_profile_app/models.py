"""
[models.py]
사용자 프로필 및 시간표 관련 데이터 모델 정의 모듈

업데이트 내용:
1. 요일별(월~일) 시간표 선택 지원 (WeeklyScheduleData)
2. 취미 7대 카테고리(게임, 식사, 운동, 담화, 공부, 술, 문화) 선호도(1~5점) 모델 (HobbyPreferenceData)
3. 인원 선호도 및 전체 사용자 프로필 모델 통합
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any
from datetime import datetime

# 요일 목록 정의 (월요일 ~ 일요일)
DAYS_OF_WEEK = ["월", "화", "수", "목", "금", "토", "일"]

# 취미 7대 카테고리 정의
HOBBY_CATEGORIES = ["게임", "식사", "운동", "담화", "공부", "술", "문화"]


@dataclass
class TimeSlot:
    """
    30분 단위의 시간 슬롯을 나타내는 모델
    예: code="a1", start_time="09:00", end_time="09:30"
    """
    code: str        # 슬롯 코드 (예: a1, b1, a2, b2, ... a9, b9)
    start_time: str  # 시작 시간 (예: "09:00")
    end_time: str    # 종료 시간 (예: "09:30")

    @property
    def label(self) -> str:
        """UI에 표시하기 좋은 형태의 문자열 반환 (예: '[a1] 09:00 ~ 09:30')"""
        return f"[{self.code}] {self.start_time} ~ {self.end_time}"

    def to_dict(self) -> Dict[str, str]:
        return {
            "code": self.code,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "label": self.label
        }


@dataclass
class WeeklyScheduleData:
    """
    [업데이트] 요일별 시간표 데이터를 담는 모델
    - all_slots: 9:00 ~ 18:00까지의 18개 기본 슬롯 목록
    - weekly_selected_slots: 요일별로 선택된 슬롯 코드 목록 딕셔너리
      예: {"월": ["a1", "b1"], "화": ["a2"], "수": [], ...}
    """
    all_slots: List[TimeSlot] = field(default_factory=list)
    weekly_selected_slots: Dict[str, List[str]] = field(default_factory=lambda: {day: [] for day in DAYS_OF_WEEK})

    @property
    def total_selected_count(self) -> int:
        """모든 요일에서 선택된 총 슬롯 개수 반환"""
        return sum(len(codes) for codes in self.weekly_selected_slots.values())

    def get_summary_by_day(self) -> Dict[str, str]:
        """각 요일별로 사람이 읽기 쉬운 요약 문자열 반환"""
        slot_map = {s.code: s for s in self.all_slots}
        summary = {}
        for day, codes in self.weekly_selected_slots.items():
            if not codes:
                summary[day] = "선택 없음"
            else:
                summary[day] = ", ".join(f"{c}({slot_map[c].start_time}~{slot_map[c].end_time})" for c in codes if c in slot_map)
        return summary

    @property
    def full_summary(self) -> str:
        """전체 요일 요약을 하나의 깔끔한 문자열로 반환 (선택된 요일만 표시)"""
        day_summaries = self.get_summary_by_day()
        active_days = [f"[{day}] {text}" for day, text in day_summaries.items() if text != "선택 없음"]
        if not active_days:
            return "선택된 시간표가 없습니다."
        return "\n".join(active_days)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "weekly_selected_slots": self.weekly_selected_slots,
            "total_selected_count": self.total_selected_count,
            "day_summaries": self.get_summary_by_day(),
            "full_summary": self.full_summary,
            "all_slots": [s.to_dict() for s in self.all_slots]
        }


@dataclass
class HobbyPreferenceData:
    """
    [업데이트] 취미 7개 카테고리별 선호도 데이터 (1점 ~ 5점)
    - 게임, 식사, 운동, 담화, 공부, 술, 문화
    """
    scores: Dict[str, int] = field(default_factory=lambda: {cat: 3 for cat in HOBBY_CATEGORIES})

    def get_score(self, category: str) -> int:
        """특정 취미 카테고리의 점수 조회"""
        return self.scores.get(category, 3)

    def set_score(self, category: str, score: int):
        """특정 취미 카테고리의 점수 설정 (1~5)"""
        if 1 <= score <= 5:
            self.scores[category] = score

    def to_dict(self) -> Dict[str, int]:
        return dict(self.scores)


@dataclass
class UserProfile:
    """
    사용자 전체 프로필 정보 모델
    기본 인적사항(이름, 학과) + 요일별 시간표 + 취미 선호도(7개) + 인원 선호도 포함
    """
    user_id: str                              # 고유 식별자
    name: str                                 # 사용자 이름
    department: str                           # 학과
    weekly_schedule: WeeklyScheduleData       # 요일별 시간표 정보
    hobby_preference: HobbyPreferenceData     # 취미 7개 카테고리별 선호도
    people_preference: int = 3                # 함께할 인원 선호도 (1~5점)
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    def to_dict(self) -> Dict[str, Any]:
        """팀원들이 JSON이나 딕셔너리로 쉽게 변환할 수 있도록 제공하는 메서드"""
        return {
            "user_id": self.user_id,
            "name": self.name,
            "department": self.department,
            "weekly_schedule": self.weekly_schedule.to_dict(),
            "hobby_preference": self.hobby_preference.to_dict(),
            "people_preference": self.people_preference,
            "created_at": self.created_at
        }
