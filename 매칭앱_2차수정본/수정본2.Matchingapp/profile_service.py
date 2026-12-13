from data import get_user_by_id, data_lock
from service import ScheduleService
from models import DAYS_OF_WEEK
from user_data import ACTIVITIES
WEEKDAYS=("월","화","수","목","금") #수업 시간표는 평일만 관리
SLOTS=ScheduleService.generate_default_time_slots() # 기존 프로필 슬롯 생성 알고리즘 재사용

def save_profile(uid,name,department,hobby,selected,scores,people):
    if not name.strip() or not department.strip(): raise ValueError('이름과 학과를 입력하세요.')
    if not 1<=people<=5 or any(not 1<=scores.get(a,0)<=5 for a in ACTIVITIES): raise ValueError('선호도는 1~5점입니다.')
    valid={s.code for s in SLOTS}
    if any(not set(selected.get(d,[]))<=valid for d in DAYS_OF_WEEK): raise ValueError('잘못된 시간표입니다.')
    with data_lock:
        u=get_user_by_id(uid)
        if not u or u['is_banned'] or not u['verified'] or u['role']!='user': raise PermissionError('이용 권한이 없습니다.')
        if name.strip()!=u['name'] or department.strip()!=u['department']: raise ValueError('인증된 이름과 학과는 변경할 수 없습니다.')
        u.update(hobby=hobby.strip(),weekly_selected_slots={d:[s.code for s in SLOTS if s.code in selected.get(d,[])] for d in WEEKDAYS},schedule_mode='classes',free_time={d:[(s.start_time,s.end_time) for s in SLOTS if d not in WEEKDAYS or s.code not in selected.get(d,[])] for d in DAYS_OF_WEEK},preferences=dict(scores),preferred_people=people,profile_complete=True)
