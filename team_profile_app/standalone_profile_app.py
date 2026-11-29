"""
[standalone_profile_app.py]
단일 파일 버전 (All-in-One) 사용자 프로필 및 요일별 시간표/취미 선호도 시스템

업데이트 내용:
1. 요일별(월~일) 독립적인 30분 단위 시간표 설정
2. 취미 7대 카테고리(게임, 식사, 운동, 담화, 공부, 술, 문화) 1~5점 선호도 설정
3. 인원 선호도 설정 및 종합 프로필 카드 UI 반환
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
import json
import os
import uuid
import tkinter as tk
from tkinter import ttk, messagebox


# ==============================================================================
# 1. CONSTANTS & MODELS (상수 및 데이터 모델)
# ==============================================================================

DAYS_OF_WEEK = ["월", "화", "수", "목", "금", "토", "일"]
HOBBY_CATEGORIES = ["게임", "식사", "운동", "담화", "공부", "술", "문화"]
HOBBY_ICONS = {
    "게임": "🎮",
    "식사": "🍴",
    "운동": "⚽",
    "담화": "💬",
    "공부": "📖",
    "술": "🍻",
    "문화": "🎬"
}


@dataclass
class TimeSlot:
    code: str
    start_time: str
    end_time: str

    @property
    def label(self) -> str:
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
    """요일별 시간표 모델"""
    all_slots: List[TimeSlot] = field(default_factory=list)
    weekly_selected_slots: Dict[str, List[str]] = field(default_factory=lambda: {d: [] for d in DAYS_OF_WEEK})

    @property
    def total_selected_count(self) -> int:
        return sum(len(codes) for codes in self.weekly_selected_slots.values())

    def get_summary_by_day(self) -> Dict[str, str]:
        slot_map = {s.code: s for s in self.all_slots}
        summary = {}
        for day, codes in self.weekly_selected_slots.items():
            if not codes:
                summary[day] = "선택 없음"
            else:
                summary[day] = ", ".join(f"{c}({slot_map[c].start_time}~{slot_map[c].end_time})" for c in codes if c in slot_map)
        return summary

    def to_dict(self) -> Dict[str, Any]:
        return {
            "weekly_selected_slots": self.weekly_selected_slots,
            "total_selected_count": self.total_selected_count,
            "day_summaries": self.get_summary_by_day(),
            "all_slots": [s.to_dict() for s in self.all_slots]
        }


@dataclass
class HobbyPreferenceData:
    """취미 7개 카테고리별 선호도 모델 (1~5점)"""
    scores: Dict[str, int] = field(default_factory=lambda: {cat: 3 for cat in HOBBY_CATEGORIES})

    def get_score(self, category: str) -> int:
        return self.scores.get(category, 3)

    def to_dict(self) -> Dict[str, int]:
        return dict(self.scores)


@dataclass
class UserProfile:
    """사용자 전체 프로필 모델"""
    user_id: str
    name: str
    department: str
    weekly_schedule: WeeklyScheduleData
    hobby_preference: HobbyPreferenceData
    people_preference: int = 3
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "name": self.name,
            "department": self.department,
            "weekly_schedule": self.weekly_schedule.to_dict(),
            "hobby_preference": self.hobby_preference.to_dict(),
            "people_preference": self.people_preference,
            "created_at": self.created_at
        }


# ==============================================================================
# 2. DATABASE LAYER
# ==============================================================================

class BaseScheduleDatabase(ABC):
    @abstractmethod
    def save_schedule(self, user_id: str, schedule_data: WeeklyScheduleData) -> bool:
        pass


class BaseUserDatabase(ABC):
    @abstractmethod
    def save_user_profile(self, user_profile: UserProfile) -> bool:
        pass


class JSONScheduleDatabase(BaseScheduleDatabase):
    def __init__(self, filepath: str = "schedule_database.json"):
        self.filepath = filepath
        if not os.path.exists(self.filepath):
            self._save_file({})

    def _load_file(self) -> Dict[str, Any]:
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_file(self, data: Dict[str, Any]):
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def save_schedule(self, user_id: str, schedule_data: WeeklyScheduleData) -> bool:
        data = self._load_file()
        data[user_id] = schedule_data.to_dict()
        self._save_file(data)
        print(f"[시간표 DB 저장 완료] User ID: {user_id}")
        return True


class JSONUserDatabase(BaseUserDatabase):
    def __init__(self, filepath: str = "user_database.json"):
        self.filepath = filepath
        if not os.path.exists(self.filepath):
            self._save_file({})

    def _load_file(self) -> Dict[str, Any]:
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_file(self, data: Dict[str, Any]):
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def save_user_profile(self, user_profile: UserProfile) -> bool:
        data = self._load_file()
        data[user_profile.user_id] = user_profile.to_dict()
        self._save_file(data)
        print(f"[사용자 프로필 DB 저장 완료] 이름: {user_profile.name}")
        return True


# ==============================================================================
# 3. SERVICE LAYER
# ==============================================================================

class ScheduleService:
    @staticmethod
    def generate_default_time_slots() -> List[TimeSlot]:
        slots: List[TimeSlot] = []
        for hour in range(9, 18):
            n = hour - 9 + 1
            slots.append(TimeSlot(code=f"a{n}", start_time=f"{hour:02d}:00", end_time=f"{hour:02d}:30"))
            slots.append(TimeSlot(code=f"b{n}", start_time=f"{hour:02d}:30", end_time=f"{hour+1:02d}:00"))
        return slots

    @classmethod
    def create_weekly_schedule_data(cls, weekly_selected_slots: Dict[str, List[str]]) -> WeeklyScheduleData:
        all_slots = cls.generate_default_time_slots()
        complete_weekly = {day: weekly_selected_slots.get(day, []) for day in DAYS_OF_WEEK}
        return WeeklyScheduleData(all_slots=all_slots, weekly_selected_slots=complete_weekly)


class ProfileService:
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
        if not name.strip():
            return False, "이름을 입력해주세요.", None
        if not department.strip():
            return False, "학과를 입력해주세요.", None

        for cat in HOBBY_CATEGORIES:
            score = hobby_scores.get(cat, 3)
            if not (1 <= score <= 5):
                return False, f"'{cat}' 취미 선호도는 1~5점이어야 합니다.", None

        if not (1 <= people_preference <= 5):
            return False, "인원 선호도는 1~5점이어야 합니다.", None

        if not user_id:
            user_id = f"user_{name.strip()}_{uuid.uuid4().hex[:6]}"

        weekly_schedule = ScheduleService.create_weekly_schedule_data(weekly_selected_slots)
        hobby_pref = HobbyPreferenceData(scores=hobby_scores)

        user_profile = UserProfile(
            user_id=user_id,
            name=name.strip(),
            department=department.strip(),
            weekly_schedule=weekly_schedule,
            hobby_preference=hobby_pref,
            people_preference=people_preference
        )

        try:
            self.schedule_db.save_schedule(user_id, weekly_schedule)
            self.user_db.save_user_profile(user_profile)
            return True, "성공적으로 저장되었습니다.", user_profile
        except Exception as e:
            return False, f"DB 저장 오류: {str(e)}", None


# ==============================================================================
# 4. PRESENTATION LAYER (Tkinter UI)
# ==============================================================================

class ProfileAppUI:
    def __init__(self, root: tk.Tk, profile_service: ProfileService):
        self.root = root
        self.profile_service = profile_service

        self.root.title("사용자 프로필 & 요일별 시간표 등록 시스템 (팀 프로젝트용)")
        self.root.geometry("820x920")
        self.root.minsize(750, 780)

        self.weekly_selected_slots: Dict[str, Dict[str, tk.BooleanVar]] = {}
        self.weekly_slot_buttons: Dict[str, Dict[str, tk.Button]] = {}
        self.time_slots: List[TimeSlot] = ScheduleService.generate_default_time_slots()
        self.hobby_pref_vars: Dict[str, tk.IntVar] = {}

        self.PRIMARY_COLOR = "#2563EB"
        self.BG_COLOR = "#F8FAFC"
        self.SLOT_DEFAULT_BG = "#E2E8F0"
        self.SLOT_SELECTED_BG = "#3B82F6"

        self.root.configure(bg=self.BG_COLOR)
        self.setup_ui()

    def setup_ui(self):
        canvas = tk.Canvas(self.root, bg=self.BG_COLOR, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=canvas.yview)
        scroll_frame = ttk.Frame(canvas)

        scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas_window = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.bind('<Configure>', lambda e: canvas.itemconfig(canvas_window, width=e.width))

        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))

        # 1. 헤더
        header = tk.Frame(scroll_frame, bg=self.BG_COLOR, pady=12)
        header.pack(fill="x", padx=20)
        tk.Label(header, text="✨ 사용자 프로필 & 요일별 시간표 모듈", font=("Malgun Gothic", 16, "bold"), bg=self.BG_COLOR, fg="#0F172A").pack(anchor="w")
        tk.Label(header, text="요일별 시간표와 7대 취미 선호도를 입력받아 데이터베이스로 전송합니다.", font=("Malgun Gothic", 9), bg=self.BG_COLOR, fg="#64748B").pack(anchor="w")

        # 2. 기본 인적사항
        sec1 = ttk.LabelFrame(scroll_frame, text=" 1. 사용자 기본 인적사항 ", padding=10)
        sec1.pack(fill="x", padx=20, pady=5)
        g = tk.Frame(sec1)
        g.pack(fill="x")
        tk.Label(g, text="이름:", font=("Malgun Gothic", 9, "bold")).grid(row=0, column=0, sticky="w", pady=4)
        self.entry_name = ttk.Entry(g, width=22)
        self.entry_name.grid(row=0, column=1, padx=8, pady=4)
        self.entry_name.insert(0, "홍길동")

        tk.Label(g, text="학과:", font=("Malgun Gothic", 9, "bold")).grid(row=0, column=2, sticky="w", padx=(20, 0), pady=4)
        self.entry_dept = ttk.Entry(g, width=26)
        self.entry_dept.grid(row=0, column=3, padx=8, pady=4)
        self.entry_dept.insert(0, "컴퓨터공학과")

        # 3. 요일별 시간표 (Notebook 탭)
        sec2 = ttk.LabelFrame(scroll_frame, text=" 2. 요일별 시간표 설정 (09:00 ~ 18:00, 30분 단위) ", padding=10)
        sec2.pack(fill="x", padx=20, pady=5)

        self.notebook = ttk.Notebook(sec2)
        self.notebook.pack(fill="x", expand=True)

        for day in DAYS_OF_WEEK:
            tab = tk.Frame(self.notebook, bg=self.BG_COLOR, padx=8, pady=8)
            self.notebook.add(tab, text=f" {day}요일 ")

            self.weekly_selected_slots[day] = {}
            self.weekly_slot_buttons[day] = {}

            grid = tk.Frame(tab, bg=self.BG_COLOR)
            grid.pack(fill="x")

            for idx, slot in enumerate(self.time_slots):
                r, c = divmod(idx, 6)
                var = tk.BooleanVar(value=False)
                self.weekly_selected_slots[day][slot.code] = var

                btn = tk.Button(
                    grid,
                    text=f"{slot.code}\n{slot.start_time}~{slot.end_time}",
                    bg=self.SLOT_DEFAULT_BG,
                    fg="#334155",
                    font=("Malgun Gothic", 8, "bold"),
                    width=12,
                    height=2,
                    relief="groove",
                    cursor="hand2",
                    command=lambda d=day, s=slot: self.toggle_day_slot(d, s)
                )
                btn.grid(row=r, column=c, padx=3, pady=3, sticky="nsew")
                self.weekly_slot_buttons[day][slot.code] = btn

        # 요일별 요약 표시
        disp_box = tk.Frame(sec2, bg="#F1F5F9", relief="solid", bd=1, padx=8, pady=6)
        disp_box.pack(fill="x", pady=(8, 0))
        tk.Label(disp_box, text="📌 전체 요일 선택 요약:", font=("Malgun Gothic", 9, "bold"), bg="#F1F5F9").pack(anchor="w")
        self.lbl_weekly_summary = tk.Label(disp_box, text="아직 선택된 시간표가 없습니다.", font=("Malgun Gothic", 8), bg="#F1F5F9", fg=self.PRIMARY_COLOR, justify="left")
        self.lbl_weekly_summary.pack(anchor="w")

        # 4. 취미 7개 카테고리 선호도
        sec3 = ttk.LabelFrame(scroll_frame, text=" 3. 취미 카테고리별 선호도 설정 (1점 ~ 5점) ", padding=10)
        sec3.pack(fill="x", padx=20, pady=5)

        h_grid = tk.Frame(sec3)
        h_grid.pack(fill="x")

        for r_idx, cat in enumerate(HOBBY_CATEGORIES):
            var = tk.IntVar(value=3)
            self.hobby_pref_vars[cat] = var
            icon = HOBBY_ICONS.get(cat, "")

            tk.Label(h_grid, text=f"{icon} {cat}:", font=("Malgun Gothic", 9, "bold"), width=10, anchor="w").grid(row=r_idx, column=0, sticky="w", pady=3)
            rf = tk.Frame(h_grid)
            rf.grid(row=r_idx, column=1, sticky="w", padx=10, pady=3)
            for score in range(1, 6):
                ttk.Radiobutton(rf, text=f"{score}점", value=score, variable=var).pack(side="left", padx=6)

        # 5. 인원 선호도
        sec4 = ttk.LabelFrame(scroll_frame, text=" 4. 함께할 인원 선호도 설정 ", padding=10)
        sec4.pack(fill="x", padx=20, pady=5)
        self.people_pref_var = tk.IntVar(value=3)
        pf = tk.Frame(sec4)
        pf.pack(anchor="w", padx=8, pady=2)
        for score in range(1, 6):
            ttk.Radiobutton(pf, text=f"{score}점", value=score, variable=self.people_pref_var).pack(side="left", padx=8)

        # 6. 저장 버튼
        btn_box = tk.Frame(scroll_frame, pady=8)
        btn_box.pack(fill="x", padx=20)
        btn_submit = tk.Button(
            btn_box,
            text="💾 프로필 및 요일별 시간표 DB 전송",
            bg=self.PRIMARY_COLOR,
            fg="white",
            font=("Malgun Gothic", 11, "bold"),
            relief="flat",
            pady=8,
            cursor="hand2",
            command=self.on_submit
        )
        btn_submit.pack(fill="x")

        # 7. 결과 카드 표시 영역
        self.result_container = tk.Frame(scroll_frame, pady=5)
        self.result_container.pack(fill="x", padx=20, pady=(0, 20))

    def toggle_day_slot(self, day: str, slot: TimeSlot):
        var = self.weekly_selected_slots[day][slot.code]
        new_val = not var.get()
        var.set(new_val)
        btn = self.weekly_slot_buttons[day][slot.code]
        if new_val:
            btn.configure(bg=self.SLOT_SELECTED_BG, fg="white", relief="sunken")
        else:
            btn.configure(bg=self.SLOT_DEFAULT_BG, fg="#334155", relief="groove")
        self.update_weekly_display()

    def update_weekly_display(self):
        lines = []
        slot_map = {s.code: s for s in self.time_slots}
        for day in DAYS_OF_WEEK:
            selected_codes = [c for c, v in self.weekly_selected_slots[day].items() if v.get()]
            if selected_codes:
                text_slots = ", ".join(f"{c}({slot_map[c].start_time}~{slot_map[c].end_time})" for c in selected_codes if c in slot_map)
                lines.append(f"• [{day}요일 {len(selected_codes)}개] {text_slots}")

        if not lines:
            self.lbl_weekly_summary.config(text="아직 선택된 시간표가 없습니다.", fg="#64748B")
        else:
            self.lbl_weekly_summary.config(text="\n".join(lines), fg=self.PRIMARY_COLOR)

    def on_submit(self):
        name = self.entry_name.get()
        dept = self.entry_dept.get()
        weekly_selected = {day: [c for c, v in self.weekly_selected_slots[day].items() if v.get()] for day in DAYS_OF_WEEK}
        hobby_scores = {cat: var.get() for cat, var in self.hobby_pref_vars.items()}
        people_pref = self.people_pref_var.get()

        success, msg, profile = self.profile_service.register_profile(
            name=name,
            department=dept,
            weekly_selected_slots=weekly_selected,
            hobby_scores=hobby_scores,
            people_preference=people_pref
        )

        if not success:
            messagebox.showwarning("입력 확인", msg)
            return

        messagebox.showinfo("성공", f"🎉 {profile.name}님 등록 완료!\n총 {profile.weekly_schedule.total_selected_count}개 슬롯 선택")
        self.render_card(profile)

    def render_card(self, profile: UserProfile):
        for w in self.result_container.winfo_children():
            w.destroy()

        card = tk.Frame(self.result_container, bg="white", relief="solid", bd=1, padx=15, pady=12)
        card.pack(fill="x")

        tk.Label(card, text=f"📋 [등록된 프로필] {profile.name} ({profile.department})", font=("Malgun Gothic", 11, "bold"), bg="white", fg=self.PRIMARY_COLOR).pack(anchor="w")

        # 시간표
        time_box = tk.Frame(card, bg="#F8FAFC", relief="groove", bd=1, padx=8, pady=6)
        time_box.pack(fill="x", pady=6)
        tk.Label(time_box, text=f"⏰ 요일별 시간표 (총 {profile.weekly_schedule.total_selected_count}개 선택):", font=("Malgun Gothic", 8, "bold"), bg="#F8FAFC").pack(anchor="w")
        day_sums = profile.weekly_schedule.get_summary_by_day()
        active = [(d, t) for d, t in day_sums.items() if t != "선택 없음"]
        if not active:
            tk.Label(time_box, text="선택된 시간표 없음", font=("Malgun Gothic", 8), bg="#F8FAFC", fg="#64748B").pack(anchor="w")
        else:
            for d, t in active:
                tk.Label(time_box, text=f"• [{d}요일] {t}", font=("Malgun Gothic", 8), bg="#F8FAFC", fg="#2563EB", wraplength=680, justify="left").pack(anchor="w")

        # 취미 7개
        h_box = tk.Frame(card, bg="white", pady=4)
        h_box.pack(fill="x")
        tk.Label(h_box, text="🎯 취미 카테고리별 선호도:", font=("Malgun Gothic", 9, "bold"), bg="white").pack(anchor="w")
        h_grid = tk.Frame(h_box, bg="white")
        h_grid.pack(fill="x")

        for idx, cat in enumerate(HOBBY_CATEGORIES):
            r, c = divmod(idx, 2)
            sc = profile.hobby_preference.get_score(cat)
            st = ('★' * sc) + ('☆' * (5 - sc))
            icon = HOBBY_ICONS.get(cat, "")
            tk.Label(h_grid, text=f"{icon} {cat}: {st} ({sc}/5점)", font=("Malgun Gothic", 8), bg="white", fg="#D97706", width=35, anchor="w").grid(row=r, column=c, sticky="w", padx=6, pady=2)

        # 인원
        ps = profile.people_preference
        tk.Label(card, text=f"👥 함께할 인원 선호도: {'★'*ps}{'☆'*(5-ps)} ({ps}/5점)", font=("Malgun Gothic", 9, "bold"), bg="white", fg="#059669").pack(anchor="w", pady=(4, 0))


if __name__ == "__main__":
    schedule_db = JSONScheduleDatabase("schedule_database.json")
    user_db = JSONUserDatabase("user_database.json")
    service = ProfileService(schedule_db, user_db)

    root = tk.Tk()
    app = ProfileAppUI(root, service)
    root.mainloop()
