"""
[ui_tkinter.py]
Tkinter 기반의 사용자 프로필 및 요일별 시간표/취미 선호도 작성 GUI 화면

주요 기능:
1. 기본 인적사항 (이름, 학과)
2. 요일별(월~일) 탭을 통한 독립적인 30분 단위 시간표 선택 (a1~b9) 및 실시간 UI 표시
3. 취미 7개 카테고리(게임, 식사, 운동, 담화, 공부, 술, 문화) 1~5점 선호도 설정
4. 함께할 인원 선호도 (1~5점) 설정
5. DB 전송 후 요일별 시간표와 취미별 별점(★)이 포함된 종합 프로필 카드 UI 반환
"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, List
from models import TimeSlot, UserProfile, DAYS_OF_WEEK, HOBBY_CATEGORIES
from service import ScheduleService, ProfileService
from database import JSONScheduleDatabase, JSONUserDatabase


class ProfileAppUI:
    """사용자 프로필 작성 UI 클래스"""

    # 취미별 아이콘(이모지) 맵핑 (Windows 폰트 줄맞춤 최적화)
    HOBBY_ICONS = {
        "게임": "🎮",
        "식사": "🍴",
        "운동": "⚽",
        "담화": "💬",
        "공부": "📖",
        "술": "🍻",
        "문화": "🎬"
    }

    def __init__(self, root: tk.Tk, profile_service: ProfileService):
        self.root = root
        self.profile_service = profile_service

        self.root.title("사용자 프로필 & 요일별 시간표 등록 시스템")
        self.root.geometry("820x940")
        self.root.minsize(750, 780)

        # 요일별 선택된 슬롯 상태: { '월': { 'a1': BooleanVar, ... }, '화': ... }
        self.weekly_selected_slots: Dict[str, Dict[str, tk.BooleanVar]] = {}
        self.weekly_slot_buttons: Dict[str, Dict[str, tk.Button]] = {}
        self.time_slots: List[TimeSlot] = ScheduleService.generate_default_time_slots()

        # 취미 카테고리별 선호도 점수 변수: { '게임': IntVar(value=3), ... }
        self.hobby_pref_vars: Dict[str, tk.IntVar] = {}

        # UI 스타일 테마
        self.setup_styles()

        # 스크롤 가능 컨테이너
        self.setup_scrollable_container()

        # 각 UI 섹션 빌드
        self.build_header_section()
        self.build_user_info_section()
        self.build_weekly_schedule_section()
        self.build_hobby_preference_section()
        self.build_people_preference_section()
        self.build_submit_section()
        self.build_profile_card_section()

    def setup_styles(self):
        """UI 스타일 설정"""
        self.style = ttk.Style()
        self.style.theme_use("clam")

        self.PRIMARY_COLOR = "#2563EB"       # 활성 파란색
        self.PRIMARY_HOVER = "#1D4ED8"
        self.BG_COLOR = "#F8FAFC"
        self.SLOT_DEFAULT_BG = "#E2E8F0"
        self.SLOT_SELECTED_BG = "#3B82F6"
        self.TEXT_COLOR = "#1E293B"

        self.root.configure(bg=self.BG_COLOR)
        self.style.configure("TLabel", background=self.BG_COLOR, foreground=self.TEXT_COLOR, font=("Malgun Gothic", 10))
        self.style.configure("Header.TLabel", font=("Malgun Gothic", 16, "bold"), foreground="#0F172A")
        self.style.configure("Section.TLabelframe", background=self.BG_COLOR)
        self.style.configure("Section.TLabelframe.Label", font=("Malgun Gothic", 11, "bold"), foreground=self.PRIMARY_COLOR)
        self.style.configure("TNotebook", background=self.BG_COLOR)
        self.style.configure("TNotebook.Tab", font=("Malgun Gothic", 9, "bold"), padding=[12, 4])

    def setup_scrollable_container(self):
        """스크롤 가능한 컨테이너 생성"""
        self.canvas = tk.Canvas(self.root, bg=self.BG_COLOR, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=self.canvas.yview)

        self.scrollable_frame = ttk.Frame(self.canvas)
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas_frame_id = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.bind('<Configure>', lambda event: self.canvas.itemconfig(self.canvas_frame_id, width=event.width))

        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.canvas.bind_all("<MouseWheel>", lambda event: self.canvas.yview_scroll(int(-1*(event.delta/120)), "units"))

    def build_header_section(self):
        """상단 헤더"""
        header_frame = tk.Frame(self.scrollable_frame, bg=self.BG_COLOR, pady=12)
        header_frame.pack(fill="x", padx=20)

        title = ttk.Label(header_frame, text="✨ 사용자 프로필 & 요일별 시간표 시스템", style="Header.TLabel")
        title.pack(anchor="w")

        subtitle = ttk.Label(
            header_frame,
            text="요일별 시간표(월~일)와 7대 취미 선호도 및 인적사항을 입력해주세요.",
            font=("Malgun Gothic", 9),
            foreground="#64748B"
        )
        subtitle.pack(anchor="w", pady=(3, 0))

    def build_user_info_section(self):
        """기본 인적사항 (이름, 학과)"""
        section = ttk.LabelFrame(self.scrollable_frame, text=" 1. 기본 인적사항 ", style="Section.TLabelframe", padding=12)
        section.pack(fill="x", padx=20, pady=6)

        g = tk.Frame(section, bg=self.BG_COLOR)
        g.pack(fill="x")

        ttk.Label(g, text="이름:", font=("Malgun Gothic", 10, "bold")).grid(row=0, column=0, sticky="w", pady=4)
        self.entry_name = ttk.Entry(g, width=22, font=("Malgun Gothic", 10))
        self.entry_name.grid(row=0, column=1, sticky="w", padx=10, pady=4)
        self.entry_name.insert(0, "홍길동")

        ttk.Label(g, text="학과:", font=("Malgun Gothic", 10, "bold")).grid(row=0, column=2, sticky="w", padx=(25, 0), pady=4)
        self.entry_dept = ttk.Entry(g, width=26, font=("Malgun Gothic", 10))
        self.entry_dept.grid(row=0, column=3, sticky="w", padx=10, pady=4)
        self.entry_dept.insert(0, "컴퓨터공학과")

    def build_weekly_schedule_section(self):
        """[업데이트] 요일별 시간표 탭 (월~일 각 18개 슬롯)"""
        section = ttk.LabelFrame(self.scrollable_frame, text=" 2. 요일별 시간표 설정 (09:00 ~ 18:00, 30분 단위) ", style="Section.TLabelframe", padding=12)
        section.pack(fill="x", padx=20, pady=6)

        info_lbl = ttk.Label(
            section,
            text="💡 상단 요일 탭을 눌러 요일마다 원하는 시간 슬롯을 클릭하세요 (a1~b9):",
            font=("Malgun Gothic", 9),
            foreground="#475569"
        )
        info_lbl.pack(anchor="w", pady=(0, 8))

        # 요일별 탭(Notebook) 위젯 생성
        self.notebook = ttk.Notebook(section)
        self.notebook.pack(fill="x", expand=True)

        # 월~일 각 탭 생성 및 시간표 버튼 배치
        for day in DAYS_OF_WEEK:
            tab_frame = tk.Frame(self.notebook, bg=self.BG_COLOR, padx=10, pady=10)
            self.notebook.add(tab_frame, text=f" {day}요일 ")

            self.weekly_selected_slots[day] = {}
            self.weekly_slot_buttons[day] = {}

            # 버튼 그리드 프레임 (3행 x 6열 = 18개 슬롯)
            btn_grid = tk.Frame(tab_frame, bg=self.BG_COLOR)
            btn_grid.pack(fill="x")

            for idx, slot in enumerate(self.time_slots):
                r = idx // 6
                c = idx % 6

                var = tk.BooleanVar(value=False)
                self.weekly_selected_slots[day][slot.code] = var

                btn = tk.Button(
                    btn_grid,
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

        # 실시간 선택된 시간표 요약 표시 박스
        disp_box = tk.Frame(section, bg="#F1F5F9", relief="solid", bd=1, padx=10, pady=8)
        disp_box.pack(fill="x", pady=(10, 0))

        tk.Label(disp_box, text="📌 전체 요일 선택 요약:", font=("Malgun Gothic", 9, "bold"), bg="#F1F5F9").pack(anchor="w")
        self.lbl_weekly_summary = tk.Label(
            disp_box,
            text="아직 선택된 시간표가 없습니다.",
            font=("Malgun Gothic", 8),
            bg="#F1F5F9",
            fg=self.PRIMARY_COLOR,
            justify="left"
        )
        self.lbl_weekly_summary.pack(anchor="w", pady=(2, 0))

    def toggle_day_slot(self, day: str, slot: TimeSlot):
        """특정 요일의 슬롯 토글 처리"""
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
        """요일별 선택된 시간표 실시간 UI 갱신"""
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

    def build_hobby_preference_section(self):
        """[업데이트] 취미 7대 카테고리(게임, 식사, 운동, 담화, 공부, 술, 문화) 1~5점 선호도 설정"""
        section = ttk.LabelFrame(self.scrollable_frame, text=" 3. 취미 카테고리별 선호도 설정 (1점 ~ 5점) ", style="Section.TLabelframe", padding=12)
        section.pack(fill="x", padx=20, pady=6)

        info = ttk.Label(
            section,
            text="💡 각 활동에 대한 본인의 선호도를 1점(비선호)부터 5점(매우 선호)까지 선택하세요:",
            font=("Malgun Gothic", 9),
            foreground="#475569"
        )
        info.pack(anchor="w", pady=(0, 8))

        grid = tk.Frame(section, bg=self.BG_COLOR)
        grid.pack(fill="x", padx=5)

        # 7개 카테고리 각각에 1~5점 라디오 버튼 배치
        for row_idx, cat in enumerate(HOBBY_CATEGORIES):
            icon = self.HOBBY_ICONS.get(cat, "✨")
            var = tk.IntVar(value=3)  # 기본값 3점
            self.hobby_pref_vars[cat] = var

            # 카테고리 이름 레이블
            lbl_text = f"{icon} {cat}:"
            ttk.Label(grid, text=lbl_text, font=("Malgun Gothic", 9, "bold"), width=10).grid(row=row_idx, column=0, sticky="w", pady=4)

            # 1점 ~ 5점 라디오 버튼
            radio_box = tk.Frame(grid, bg=self.BG_COLOR)
            radio_box.grid(row=row_idx, column=1, sticky="w", padx=10, pady=4)

            for score in range(1, 6):
                r = ttk.Radiobutton(
                    radio_box,
                    text=f"{score}점",
                    value=score,
                    variable=var
                )
                r.pack(side="left", padx=8)

    def build_people_preference_section(self):
        """인원 선호도 (1~5점)"""
        section = ttk.LabelFrame(self.scrollable_frame, text=" 4. 함께할 인원 선호도 설정 ", style="Section.TLabelframe", padding=12)
        section.pack(fill="x", padx=20, pady=6)

        ttk.Label(section, text="• 함께할 인원 규모 선호도 (1점: 혼자/소수  ~  5점: 다수):", font=("Malgun Gothic", 9, "bold")).pack(anchor="w")

        self.people_pref_var = tk.IntVar(value=3)
        p_box = tk.Frame(section, bg=self.BG_COLOR)
        p_box.pack(anchor="w", padx=10, pady=4)

        for score in range(1, 6):
            r = ttk.Radiobutton(p_box, text=f"{score}점", value=score, variable=self.people_pref_var)
            r.pack(side="left", padx=8)

    def build_submit_section(self):
        """DB 전송 버튼"""
        btn_frame = tk.Frame(self.scrollable_frame, bg=self.BG_COLOR, pady=10)
        btn_frame.pack(fill="x", padx=20)

        btn_submit = tk.Button(
            btn_frame,
            text="💾 프로필 및 요일별 시간표 DB 전송",
            bg=self.PRIMARY_COLOR,
            fg="white",
            activebackground=self.PRIMARY_HOVER,
            activeforeground="white",
            font=("Malgun Gothic", 11, "bold"),
            relief="flat",
            pady=10,
            cursor="hand2",
            command=self.on_submit
        )
        btn_submit.pack(fill="x")

    def build_profile_card_section(self):
        """결과 카드 UI 표시 영역"""
        self.result_container = tk.Frame(self.scrollable_frame, bg=self.BG_COLOR, pady=5)
        self.result_container.pack(fill="x", padx=20, pady=(0, 25))

    def on_submit(self):
        """등록 버튼 클릭 처리"""
        name = self.entry_name.get()
        dept = self.entry_dept.get()

        # 요일별 선택된 슬롯 딕셔너리 추출
        weekly_selected = {}
        for day in DAYS_OF_WEEK:
            weekly_selected[day] = [c for c, v in self.weekly_selected_slots[day].items() if v.get()]

        # 취미별 점수 추출
        hobby_scores = {cat: var.get() for cat, var in self.hobby_pref_vars.items()}
        people_pref = self.people_pref_var.get()

        # 서비스 호출
        success, message, profile = self.profile_service.register_profile(
            name=name,
            department=dept,
            weekly_selected_slots=weekly_selected,
            hobby_scores=hobby_scores,
            people_preference=people_pref
        )

        if not success:
            messagebox.showwarning("입력 확인", message)
            return

        total_slots = profile.weekly_schedule.total_selected_count
        messagebox.showinfo(
            "등록 완료",
            f"🎉 {profile.name}님의 프로필과 요일별 시간표가 DB에 전송되었습니다!\n"
            f"- 선택된 총 시간표 슬롯: {total_slots}개\n"
            f"- 취미 7개 카테고리 선호도 저장 완료"
        )

        # 결과 카드 렌더링
        self.render_user_profile_card(profile)

    def render_user_profile_card(self, profile: UserProfile):
        """[업데이트] 등록된 사용자 프로필 카드 UI 생성 및 반환"""
        for w in self.result_container.winfo_children():
            w.destroy()

        card = tk.Frame(self.result_container, bg="white", relief="solid", bd=1, padx=20, pady=15)
        card.pack(fill="x")

        # 카드 헤더
        h_frame = tk.Frame(card, bg="white")
        h_frame.pack(fill="x", pady=(0, 8))
        tk.Label(h_frame, text=f"📋 [등록된 프로필] {profile.name} ({profile.department})", font=("Malgun Gothic", 12, "bold"), bg="white", fg=self.PRIMARY_COLOR).pack(side="left")
        tk.Label(h_frame, text=f"등록: {profile.created_at}", font=("Malgun Gothic", 8), bg="white", fg="#94A3B8").pack(side="right")

        # 구분선
        tk.Frame(card, height=1, bg="#E2E8F0").pack(fill="x", pady=4)

        # 1. 요일별 시간표 정보
        time_frame = tk.Frame(card, bg="#F8FAFC", padx=10, pady=8, relief="groove", bd=1)
        time_frame.pack(fill="x", pady=6)

        total_cnt = profile.weekly_schedule.total_selected_count
        tk.Label(time_frame, text=f"⏰ 요일별 시간표 (총 {total_cnt}개 슬롯 선택)", font=("Malgun Gothic", 9, "bold"), bg="#F8FAFC", fg="#1E293B").pack(anchor="w")

        day_summaries = profile.weekly_schedule.get_summary_by_day()
        active_days = [(day, text) for day, text in day_summaries.items() if text != "선택 없음"]

        if not active_days:
            tk.Label(time_frame, text="선택된 시간표가 없습니다.", font=("Malgun Gothic", 8), bg="#F8FAFC", fg="#64748B").pack(anchor="w")
        else:
            for day, text in active_days:
                tk.Label(time_frame, text=f"• [{day}요일] {text}", font=("Malgun Gothic", 8), bg="#F8FAFC", fg="#2563EB", wraplength=700, justify="left").pack(anchor="w", pady=1)

        # 2. 취미 7개 카테고리 선호도 별점(★) 표시
        hobby_frame = tk.Frame(card, bg="white", pady=6)
        hobby_frame.pack(fill="x")

        tk.Label(hobby_frame, text="🎯 취미 카테고리별 선호도:", font=("Malgun Gothic", 9, "bold"), bg="white", fg="#1E293B").pack(anchor="w", pady=(0, 4))

        hobby_grid = tk.Frame(hobby_frame, bg="white")
        hobby_grid.pack(fill="x")

        # 7개 취미를 2열로 정렬하여 표시
        for idx, cat in enumerate(HOBBY_CATEGORIES):
            r = idx // 2
            c = idx % 2
            score = profile.hobby_preference.get_score(cat)
            stars = ('★' * score) + ('☆' * (5 - score))
            icon = self.HOBBY_ICONS.get(cat, "")

            text_display = f"{icon} {cat}: {stars} ({score}/5점)"
            tk.Label(hobby_grid, text=text_display, font=("Malgun Gothic", 9), bg="white", fg="#D97706", width=35, anchor="w").grid(row=r, column=c, sticky="w", padx=10, pady=2)

        # 3. 인원 선호도 표시
        p_score = profile.people_preference
        p_stars = ('★' * p_score) + ('☆' * (5 - p_score))
        tk.Label(card, text=f"👥 함께할 인원 선호도: {p_stars} ({p_score}/5점)", font=("Malgun Gothic", 9, "bold"), bg="white", fg="#059669").pack(anchor="w", pady=(6, 0))


def start_app():
    root = tk.Tk()
    schedule_db = JSONScheduleDatabase("schedule_database.json")
    user_db = JSONUserDatabase("user_database.json")
    service = ProfileService(schedule_db, user_db)
    app = ProfileAppUI(root, service)
    root.mainloop()


if __name__ == "__main__":
    start_app()
