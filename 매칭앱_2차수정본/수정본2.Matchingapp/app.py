"""CampusMate 통합 Streamlit UI. 실행: python -m streamlit run app.py"""
import html
from datetime import datetime, time, date, timedelta
import streamlit as st
from data import ROOMS, get_user_by_id, is_admin
from auth import login, register, get_public_user, can_use_service, MIN_PASSWORD_LENGTH, get_admin_users
from verification import find_school, MAX_PDF_BYTES, get_verification_requests, review_certificate
from matching_cmd_ngram_chat import DAY_ORDER, search_rooms, filter_by_time, sort_rooms
from room_service import find_room, owned_room as find_owned_room, room_closed, query_rooms, create_room, act
from profile_service import SLOTS, save_profile, WEEKDAYS
from report_service import submit_report, list_reports, resolve_report
from pathlib import Path
import streamlit.components.v1 as components
from timetable import cell, valid_range, timetable_search
from admin_service import set_banned
from friend_service import friend_view, friend_action, blocked_chat_ids
st.set_page_config(page_title="CampusMate", page_icon="🎓", layout="wide")
ACTIVITIES = ("운동", "식사", "게임", "담화", "공부", "술", "문화활동")
DAYS = tuple(DAY_ORDER)
ACTIVITY_ICONS = {
    "운동": "⚽", "식사": "☕", "게임": "🎮", "담화": "💬",
    "공부": "📚", "술": "🍻", "문화활동": "🎬",
}
SORT_LABELS = ["검색 관련도·취향순", "시간순", "인원수순", "취미 선호도순", "시간대별"]

CSS = """
<style>
:root { --ink:#202344; --muted:#777d9f; --accent:#797ce2; --border:#e5e7f3; }
.stApp { background: linear-gradient(165deg,#ffffff 5%,#faf9ff 62%,#f6f5ff 100%); }
.block-container { max-width:1120px; padding-top:1.45rem; padding-bottom:4rem; }
#MainMenu, header[data-testid="stHeader"] { background:transparent; }
h1,h2,h3 { color:var(--ink); }
.cm-brand { text-align:center; font-size:2rem; font-weight:800; color:#353957; letter-spacing:-1px; margin:0 0 8px; }
.cm-brand span { color:#8e90ec; }
.cm-sub { color:#777d9f; text-align:center; margin-top:-4px; margin-bottom:1.5rem; font-size:.92rem; }
.cm-hero { border:1px solid #e6e6f4; background:#ffffffd9; border-radius:22px; padding:23px 26px; box-shadow:0 4px 20px #26265e0a; margin-bottom:18px; }
.cm-title { font-size:1.15rem; font-weight:750; color:#202344; }
.cm-muted { font-size:.9rem; color:#858aa4; }
.cm-room { padding:0; margin:0; background:transparent; }
/* st.container 안에 카드 본문과 버튼을 나란히 넣어 버튼 아래 빈 공간을 없앱니다. */
div[class*="st-key-room_card_"] { background:#fff; border-radius:20px; margin-bottom:5px; }
div[class*="st-key-room_card_"] [data-testid="stVerticalBlock"] { gap:.35rem; }
div[class*="st-key-room_card_"] [data-testid="stHorizontalBlock"] { align-items:center; }

.cm-room-top { display:flex; gap:17px; align-items:start; }
.cm-icon { flex-shrink:0; font-size:1.9rem; background:#f0efff; border-radius:17px; padding:13px; line-height:1.3; }
.cm-room-info { min-width:0; flex:1; }
.cm-extra { color:#737998; font-size:.84rem; margin-top:6px; white-space:pre-wrap; overflow-wrap:anywhere; }

.cm-room-title { font-size:1.14rem; font-weight:760; color:#242541; margin-bottom:6px; }
.cm-meta { color:#7c809c; font-size:.88rem; margin:6px 0; }
.cm-tag { display:inline-block; background:#eeedff; color:#6067ac; border-radius:40px; padding:3px 12px; font-size:.8rem; margin:4px 5px 0 0; }
.cm-full { background:#fff0f0;color:#bf5561; }
.cm-chat { background:#f3f2ff; border-radius:17px; padding:12px 16px; margin:7px 0; }
.cm-chat-author { font-size:.8rem; font-weight:700; color:#676c9a; margin-bottom:4px; }
.cm-chat-text { color:#303454; overflow-wrap:anywhere; }
.cm-panel { border:1px solid #e5e7f2; border-radius:20px; background:#fff; padding:18px; }
div.stButton>button[kind="primary"],div.stFormSubmitButton>button[kind="primary"] { background:#686bc9; border-color:#686bc9; color:white; border-radius:12px; }
div.stButton>button,div.stFormSubmitButton>button { border-radius:12px; }
[data-testid="stMetricValue"] { color:#5e63aa; }
div[class*="st-key-nav_timetable"] button[kind="secondary"], div[class*="st-key-nav_rooms"] button[kind="secondary"] {background:#eeedff;color:#676aab;border-color:#e5e5fa;}
div[class*="st-key-nav_timetable"] button[kind="primary"], div[class*="st-key-nav_rooms"] button[kind="primary"] {background:#5659b5;color:white;border-color:#5659b5;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def e(value): #예외 처리
    return html.escape(str(value), quote=True)


def init_state():
    defaults = { #프로그램 처음 실행시 사용할 기본값들
        "page":"login", "user_id":None, "current_user_id":None, "tab":"timetable", "search_keyword":"", "sort_label":SORT_LABELS[0], "time_condition":None, "flash":"", "selected_room_id":None, "prefill":None, "slot_selection":None, "week_start":date.today()-timedelta(days=date.today().weekday()),
    }
    for key,value in defaults.items():
        if key not in st.session_state: #매번 사용자와 상호작용시 변경된 값은 변경/아니면 유지
            st.session_state[key]=value

def user(): return get_user_by_id(st.session_state.user_id)
def owned_room(): #현재 사용자가 만든 방 확인(마감된 방도 포함)
    return find_owned_room(st.session_state.user_id)

def navigate(page, room_id=None): #거의 main함수라고 보면됨
    if page=="room":
        st.session_state.selected_room_id=room_id #방id 저장후 room_page로 이동
    st.session_state.page=page
    st.rerun()

def move_page(page): navigate(page)
def logout():
    st.session_state.clear() # 로그인 계정별 UI 상태 초기화
    st.rerun()

def flash(message):
    st.session_state.flash = message


def show_flash():
    if st.session_state.get("auth_flash"):
        st.success(st.session_state.pop("auth_flash"))
    if st.session_state.flash:
        st.success(st.session_state.flash)
        st.session_state.flash = ""


def header(subtitle="공강에 어울리는 사람들과 연결되는 공간"):
    st.markdown('<div class="cm-brand">🎓 Campus<span>Mate</span></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="cm-sub">{e(subtitle)}</div>', unsafe_allow_html=True)


def list_rooms(): #검색or정렬 시 보여줄 방 목록 만드는 함수
    mapping={"시간순":"1","인원수순":"2","취미 선호도순":"3","시간대별":"4"}
    return query_rooms(st.session_state.user_id,st.session_state.search_keyword,st.session_state.time_condition,mapping.get(st.session_state.sort_label)) # 공통 검색 알고리즘

def room_card(room): #목록의 매칭방 한개의 ui
    icon = ACTIVITY_ICONS.get(room["activity"], "🎯")
    full = room_closed(room) #수동 마감과 정원 마감 모두 표시
    status = '<span class="cm-tag cm-full">마감</span>' if full else ""
    place_text = (room.get("location") or "").strip()
    with st.container(border=True, key=f"room_card_{room['id']}"):
        left, right = st.columns([5.2, 1.1], vertical_alignment="center", gap="medium")
        with left:
            location_meta = f' &nbsp; 📍 {e(place_text)}' if place_text else ""
            st.markdown(
                f'<div class="cm-room"><div class="cm-room-top">'
                f'<div class="cm-icon">{icon}</div><div class="cm-room-info">'
                f'<div class="cm-room-title">{e(room["title"])} {status}</div>'
                f'<div class="cm-meta">🗓 {e(room["date"])} · {e(room["day"])}요일 {e(room["start"])} ~ {e(room["end"])}'
                f' &nbsp; 👥 {room["people"]}/{room["capacity"]}명 &nbsp; · 방 #{room["id"]}'
                f'{location_meta}</div>'
                f'<span class="cm-tag">#{e(room["activity"])}</span>'
                f'</div></div></div>', unsafe_allow_html=True,
            )
        with right:
            if st.button("방 보기 →", key=f"open_{room['id']}", use_container_width=True):
                navigate("room", room["id"])


def home_page(): #list_rooms() + room_card()로 메인화면 구성 함수 / 홈페이지 함수
    st.markdown('<div class="cm-title">매칭방 둘러보기</div><div class="cm-muted">기존 100개 방과 새로 생성한 방을 검색할 수 있습니다.</div>', unsafe_allow_html=True)

    search_area, create_area = st.columns([5.7, 1.3], vertical_alignment="bottom", gap="small") # 검색 입력 + 검색 버튼 + 방 생성 버튼을 모두 같은 가로줄에 배치
    with search_area:
        with st.form("search_form", border=False):
            input_col, submit_col = st.columns([5, 1.1], vertical_alignment="bottom", gap="small")
            with input_col:
                q = st.text_input("방 제목 또는 활동 검색", value=st.session_state.search_keyword, #검색어 값 변수 
                                  placeholder="예: 농구, 게임, 스터디", label_visibility="collapsed")
            with submit_col:
                submit = st.form_submit_button("검색", use_container_width=True) #검색 누르면 submit = true
            if submit:
                st.session_state.search_keyword = q.strip() #검색어 입력시 양쪽 공백 제거
                st.session_state.sort_label = SORT_LABELS[0] #정렬 기준을 기본값으로
                st.rerun()
    with create_area:
        if st.button("＋ 방 생성", type="primary", use_container_width=True):
            open_create() #방 생성 버튼 누르면 방생성 화면 객체로 이동

    my_rooms = [room for room in ROOMS if st.session_state.user_id in room.get("member_ids", [])] #검색조건과 무관하게 내 방에 접근
    if my_rooms:
        with st.expander("내 생성·참가 방", expanded=True):
            for room in my_rooms:
                if st.button(f"{room['title']} · {'마감' if room_closed(room) else '모집 중'}", key=f"my_room_{room['id']}", use_container_width=True):
                    navigate("room", room["id"])

    if st.session_state.search_keyword:
        st.caption(f'현재 검색어: {st.session_state.search_keyword}')
        if st.button("✕ 검색어 취소", key="clear_search"): #검색어 입력후 검색어 취소시 검색어 값 초기화후 종료
            st.session_state.search_keyword = ""
            st.rerun()

    st.selectbox("정렬 및 시간대 조건", SORT_LABELS, key="sort_label") #정렬 조건중 시간/인원/선호 - 입력만
    if st.session_state.sort_label == "시간대별": #정렬 조건중 시간대별 선택 시 일정을 자세히 입력받음
        a, b, c = st.columns([1, 1, 1])
        with a:
            day = st.selectbox("요일", DAYS, key="filter_day")
        with b:
            start = st.time_input("검색 시작", value=time(12, 0), step=1800, key="filter_start")
        with c:
            end = st.time_input("검색 종료", value=time(15, 0), step=1800, key="filter_end")
        if start >= end:
            st.warning("종료 시간은 시작 시간보다 늦어야 합니다.")
            st.session_state.time_condition = None
        else:
            st.session_state.time_condition = (day, start.strftime("%H:%M"), end.strftime("%H:%M"))
    else:
        st.session_state.time_condition = None

    found = list_rooms() #검색 알고리즘 시작
    st.markdown(f"**검색된 매칭방 {len(found)}개**")
    if not found:
        st.info("조건에 맞는 매칭방이 없습니다. 검색어 또는 시간대를 변경해 보십시오.")
    else:
        for room in found:
            room_card(room) #검색된 매칭방을 ui로 구현


def create_page(): #방 생성 페이지 함수
    st.subheader("새로운 매칭방 만들기")
    preset=st.session_state.prefill or (DAYS[date.today().weekday()],"12:00","13:00",date.today())
    if st.button("← 목록으로 돌아가기"): #목록으로 돌아가기 - home_page로 이동
        navigate("home")
    st.markdown("### 방 생성")
    with st.form(f"room_creation_{st.session_state.get('create_nonce',0)}", clear_on_submit=False): #방 생성시 room데이터 입력받음
        title = st.text_input("방 제목 *", max_chars=80, placeholder="예: 점심 농구 같이 해요")
        activity = st.selectbox("활동 *", ACTIVITIES)
        chosen_date = st.date_input("활동 날짜 *",value=preset[3]) # 날짜에서 요일 자동 계산
        day = DAYS[chosen_date.weekday()]
        col1, col2, col3 = st.columns([1, 1, 1])
        with col1:
            start = st.time_input("시작 시간 *", value=time.fromisoformat(preset[1]), step=1800)
        with col2:
            end = st.time_input("종료 시간 *", value=time.fromisoformat(preset[2]), step=1800)
        with col3:
            capacity = st.number_input("정원 (방장 포함) *", min_value=1, max_value=100, value=4, step=1)
        location = st.text_input("장소", max_chars=120, placeholder="예: 교내 운동장, 중앙도서관 2층")
        notes = st.text_area("기타", max_chars=1500,
                             placeholder="준비물, 모임 안내, 참가 전 참고사항 등을 자유롭게 작성하세요.",
                             height=125)
        st.caption("장소와 기타는 참고 정보로만 표시되며 검색·매칭 정렬에는 사용되지 않습니다.") #부가 설명
        st.caption("방을 생성하면 현재 인원은 자동으로 1명(방장)으로 설정됩니다.") #부가 설명
        submitted = st.form_submit_button("방 생성하기", type="primary", use_container_width=True)
    if submitted: # 윗줄의 submitted 활성화시 room_page로 이동
        if not title.strip(): #예외처리
            st.error("방 제목을 입력하십시오.")
        elif start >= end: #예외처리
            st.error("종료 시간은 시작 시간보다 늦어야 합니다.")
        else: #정상작동
            try:
                room=create_room(st.session_state.user_id,title,activity,day,start.strftime("%H:%M"),end.strftime("%H:%M"),int(capacity),location,notes,chosen_date.isoformat()) #입력받은 정보로 room list한개 제작
                st.session_state.prefill=None
                if st.session_state.tab=="timetable":
                    st.session_state.week_start=chosen_date-timedelta(days=chosen_date.weekday()) #변경한 활동 날짜가 속한 주로 이동
                st.session_state.slot_selection=None #생성 완료 후 이전 공강 선택 초기화
                st.session_state.grid_nonce=st.session_state.get("grid_nonce",0)+1
                flash(f"방 #{room['id']}이 생성되었습니다.")
                navigate("room",room["id"])
            except (ValueError,PermissionError) as error: st.error(str(error))

def open_create(preset=None):
    st.session_state.prefill=preset
    st.session_state.create_nonce=st.session_state.get("create_nonce",0)+1 #이전 방 생성 입력값 재사용 방지
    navigate("create")

def room_action(room,action,target=None,text=""):
    try:
        act(st.session_state.user_id,room["id"],action,target,text)
        if action in ("leave","delete"):
            flash("방에서 나왔습니다." if action=="leave" else "방이 삭제되었습니다.")
            navigate("home")
        flash({"join":"방에 참가했습니다.","close":"방이 마감되었습니다. 채팅은 유지됩니다.","kick":"참가자를 강퇴했습니다.","chat":""}.get(action,""))
        st.rerun()
    except (ValueError,PermissionError) as error: st.error(str(error))

def join(room): #해당 방 한개의 데이터만 / 방참가 함수
    room_action(room,"join")
def leave(room): #방 떠나기 함수
    room_action(room,"leave")
def remove_room(room,action): #방 삭제/마감 함수
    room_action(room,"close" if action=="마감" else "delete")

def room_page(): #방 페이지 함수
    selected_room_id = st.session_state.get("selected_room_id") #(room,id)의 id를 저장
    room = find_room(selected_room_id) #방찾기 함수로 방정보 가져옴
    if room is None: #예외처리
        flash("해당 방을 찾을 수 없습니다.")
        navigate("home") #home_page로 이동
    is_owner = room.get("owner_id") == st.session_state.user_id #방장인지 확인
    joined = st.session_state.user_id in room["member_ids"] #참가자인지 확인
    can_chat = is_owner or joined #방장or참가자면 채팅허락
    closed = room_closed(room) #현재 모집 상태 확인
    st.subheader("매칭방 상세 및 채팅")
    if st.button("← 매칭방 목록"): #매칭방 목록 - 버튼 누르면 home_page로 이동
        navigate("home")
    show_flash() 
    location_info = room.get("location", "") #장소 데이터 불러옴
    notes_info = room.get("notes", "") #기타 데이터 불러옴
    extra_html = (
        f'<div class="cm-extra">📍 장소: {e(location_info)}</div>' if location_info else ""
    )
    extra_html += (
        f'<div class="cm-extra">📝 기타: {e(notes_info)}</div>' if notes_info else ""
    )
    st.markdown( #room(1)데이터 ui
        '<div class="cm-hero">'
        f'<div class="cm-title">{ACTIVITY_ICONS.get(room["activity"], "🎯")} {e(room["title"])}</div>'
        f'<div class="cm-muted" style="margin-top:9px">'
        f'#{e(room["activity"])} &nbsp; · &nbsp; {e(room["date"])} · {e(room["day"])}요일 {e(room["start"])} ~ {e(room["end"])}'
        f' &nbsp; · &nbsp; 👥 {room["people"]}/{room["capacity"]}명'
        f' &nbsp; · &nbsp; 방 ID {room["id"]}</div>{extra_html}</div>',
        unsafe_allow_html=True,
    )

    if closed:
        st.warning("모집이 마감되었습니다. 기존 참가자는 채팅을 계속 이용할 수 있습니다.") #마감 안내
    if is_owner: #방장일시
        st.info("방장으로 참여 중입니다. 마감은 신규 참가만 제한하며 삭제는 방을 제거합니다.")
        c1, c2 = st.columns(2)
        with c1: #방 마감/삭제 ui + 입력 처리
            if st.button("방 마감", use_container_width=True, disabled=room.get("closed", False)):
                remove_room(room, "마감")
        with c2:
            if st.button("방 삭제", use_container_width=True):
                remove_room(room, "삭제")
    elif joined: #참가자일시 - (방참가 + 방나가기) ui + 입력 처리
        if st.button("방 나가기", use_container_width=True, type="primary"):
            leave(room)
    else:
        if st.button("강퇴된 방" if st.session_state.user_id in room["kicked_ids"] else ("방 참가하기" if not closed else "모집 마감"), 
                     use_container_width=True, type="primary", disabled=closed or st.session_state.user_id in room["kicked_ids"]):
            join(room)
    #room(2) ui 구현
    chat_col, info_col = st.columns([2.1, 1], gap="large")
    with chat_col:
        st.markdown("### 💬 채팅")
        chats = room.get("chats", []) if can_chat else [] #채팅 입력받음 - 초기데이터에 저장
        hidden_ids = blocked_chat_ids(st.session_state.user_id) if can_chat else set() #차단 관계 메시지 숨김
        chats = [m for m in chats if m["user_id"] not in hidden_ids]
        if chats:
            for message in chats:
                st.markdown(
                    f'<div class="cm-chat"><div class="cm-chat-author">{e(message["name"])}</div>'
                    f'<div class="cm-chat-text">{e(message["text"])}</div></div>',
                    unsafe_allow_html=True,
                )
        else:
            st.info("아직 채팅이 없습니다." if can_chat else "참가자만 채팅을 열람할 수 있습니다.")
        if can_chat:
            with st.form(f"chat_form_{room['id']}", clear_on_submit=True):
                message = st.text_input("메시지", placeholder="메시지를 입력하세요...", max_chars=500)
                sent = st.form_submit_button("전송", type="primary", use_container_width=True)
                if sent and message.strip():
                    room_action(room,"chat",text=message) #공통 채팅 저장
                elif sent:
                    st.warning("빈 메시지는 전송할 수 없습니다.")
        else:
            st.caption("채팅을 작성하려면 먼저 방에 참가하십시오.")
    with info_col:
        st.markdown("### 👥 참가 정보")
        st.metric("현재 인원", f'{room["people"]} / {room["capacity"]}')
        st.progress(min(room["people"] / room["capacity"], 1.0))
        st.write("**활동**", room["activity"])
        st.write("**요일**", room["day"])
        st.write("**시간**", f'{room["start"]} ~ {room["end"]}')
        st.write("**장소**", room.get("location") or "미입력")
        st.write("**기타**", room.get("notes") or "미입력")
        st.write("**내 역할**", "방장" if is_owner else ("참가자" if joined else "미참가"))
        st.divider()
        st.markdown("### 참가자 목록") #오른쪽 영역에 실제 참가자 목록 표시
        if can_chat: #방장 또는 참가자에게만 목록 표시
            for member_id in room.get("member_ids", []):
                member = get_user_by_id(member_id) or {} #사용자 ID로 이름 조회
                role = " · 방장" if member_id == room.get("owner_id") else " · 참가자"
                me = " (나)" if member_id == st.session_state.user_id else ""
                name_col,kick_col=st.columns([3,1])
                name_col.write(f"{'👑' if member_id == room.get('owner_id') else '👤'} {member.get('name', member_id)}{me}{role}")
                if is_owner and member_id!=room['owner_id'] and kick_col.button("강퇴",key=f"kick_{room['id']}_{member_id}"):
                    room_action(room,"kick",target=member_id) #방장만 강퇴 가능
                if member_id!=st.session_state.user_id:
                    with st.expander(f"{member.get('name',member_id)} 신고"):
                        with st.form(f"report_{room['id']}_{member_id}",clear_on_submit=True):
                            reason=st.text_area("신고 사유",max_chars=500)
                            if st.form_submit_button("신고 제출"):
                                try:
                                    submit_report(st.session_state.user_id,room["id"],member_id,reason) #일반 참가자도 신고 가능
                                    st.success("관리자에게 신고가 접수되었습니다.")
                                except (ValueError,PermissionError) as error: st.error(str(error))
        else:
            st.caption("방에 참가하면 사용자 목록을 확인할 수 있습니다.")


def register_page():
    st.subheader("회원가입")
    st.caption("증명서 정보 검사 및 관리자 승인 후 로그인할 수 있습니다.")
    keyword = st.text_input("학교 검색", placeholder="경북대학교, 영남대학교, 계명대학교")

    # find_school(): 정식 학교 이름(str) 또는 정수 0을 반환한다.
    # 모호한 검색어나 지원하지 않는 학교는 0으로 처리된다.
    school = find_school(keyword)
    if keyword.strip():
        if school == 0:
            st.error("지원 학교의 이름을 정확하게 입력하세요.")
        else:
            st.success(f"검색된 학교: {school}")
    st.caption("지원 학교: 경북대학교 · 영남대학교 · 계명대학교")

    # form을 사용하면 제출 버튼을 누를 때 입력값을 한꺼번에 받는다.
    # type='password'는 비밀번호가 화면에 그대로 표시되지 않게 한다.
    with st.form("register_form", clear_on_submit=False):
        username = st.text_input("아이디")
        password = st.text_input("비밀번호", type="password")
        st.caption(f"비밀번호는 {MIN_PASSWORD_LENGTH}자 이상이어야 합니다.")
        confirm = st.text_input("비밀번호 확인", type="password")
        name = st.text_input("이름")
        department = st.text_input("학과")
        st.subheader("학교 인증")
        st.info("학교 공식 증명서 발급 사이트에서 재학증명서 또는 등록증명서를 PDF로 발급받으세요. 이름·학교명·학과가 포함되어야 합니다. 학생증, 성적증명서, 사진 및 스캔본은 지원하지 않습니다.")
        st.caption("텍스트 기반 PDF만 지원합니다. 시연에는 가상 증명서를 사용하세요.")
        uploaded = st.file_uploader("재학·등록증명서 제출", type=["pdf"], key="register_pdf")
        st.caption("최대 5 MiB · 반려된 경우 기존 아이디, 비밀번호, 회원 정보로 재제출하세요.")
        submitted = st.form_submit_button("회원가입 신청", type="primary")

    if submitted:
        if school == 0:
            st.error("학교를 먼저 검색하세요.")
        elif uploaded is None:
            st.error("재학·등록증명서를 제출하세요.")
        elif uploaded.size > MAX_PDF_BYTES:
            st.error("PDF는 5 MiB 이하여야 합니다.")
        else:
            # PDF 검사, PBKDF2 연산 및 가입 대기 요청 저장은 auth.py가 담당한다.
            result = register(username, password, confirm, name, department,
                              school, uploaded.getvalue())
            if result["success"]:
                st.session_state.auth_flash = result["message"]
                move_page(result["next_page"])
            else:
                st.error(result["message"])

    if st.button("← 로그인으로 돌아가기", key="register_back"):
        move_page("login")


# 4. 로그인 - 기존 해시값 비교 및 이용자 제재 확인
def login_page():
    st.subheader("로그인")
    show_flash()
    with st.form("login_form", clear_on_submit=True):
        username = st.text_input("아이디")
        password = st.text_input("비밀번호", type="password")
        submitted = st.form_submit_button("로그인", type="primary")

    if submitted:
        # login()은 기존 Salt와 반복 횟수로 비밀번호를 다시 연산한다.
        # 해시 일치 및 이용 정지 여부 검사 결과가 딕셔너리로 반환된다.
        result = login(username, password)
        if result["success"]:
            # 사용자 ID만 세션에 저장한다. 비밀번호와 해시는 저장하지 않는다.
            st.session_state.current_user_id = result["user_id"]
            st.session_state.user_id = result["user_id"]
            st.session_state.auth_flash = result["message"]
            move_page(result["next_page"])
        else:
            st.error(result["message"])

    if st.button("회원가입", key="login_register"):
        move_page("register")


def render_certificate_management(admin_id):
    """제출된 증명서를 확인하고 승인 또는 반려한다."""
    if not is_admin(admin_id):
        st.error('관리자 권한이 필요합니다.')
        return
    st.subheader('재학·등록증명서 인증 관리')
    st.caption('텍스트 일치 여부와 관리자의 검토를 통한 시연용 인증입니다. 실제 진위 검증은 지원하지 않습니다.')
    requests = get_verification_requests(admin_id)
    pending = [(uid, req) for uid, req in requests if req['status'] == 'pending']
    st.write(f'검토 대기: {len(pending)}건')
    if not pending:
        st.info('검토할 증명서가 없습니다.')
    for uid, req in pending:
        user = get_public_user(uid)
        if user is None:
            continue
        with st.expander(f'ID {uid} · {user["name"]} · {user["school"]}', expanded=True):
            st.write('학과:', user['department'])
            for label, ok in req['check_result']['checks'].items():
                st.write(f'{label}: {"일치" if ok else "불일치"}')
            st.download_button('제출 PDF 열람용 다운로드', data=req['pdf_bytes'],
                               file_name=f'certificate_{uid}.pdf', mime='application/pdf',
                               key=f'certificate_download_{uid}')
            reason = st.text_input('반려 사유 (선택)', key=f'reason_{uid}')
            col1, col2 = st.columns(2)
            approve = col1.button('승인', key=f'approve_{uid}',
                                  disabled=not req['check_result']['matched'] or user['is_banned'])
            reject = col2.button('반려', key=f'reject_{uid}')
            if approve or reject:
                result = review_certificate(admin_id, uid, approve, reason)
                if result['success']:
                    st.session_state.admin_flash = result['message']
                    st.rerun()
                else:
                    st.error(result['message'])
    completed = [(uid, req) for uid, req in requests if req['status'] != 'pending']
    if completed:
        with st.expander('처리 완료 내역'):
            for uid, req in completed:
                status = '승인' if req['status'] == 'approved' else '반려'
                st.write(f'ID {uid} · {status} {req["reason"]}')


def render_service_management(admin_id):
    st.subheader("서비스 회원 관리")
    keyword=st.text_input("회원 검색 (이름, 학과, 아이디)")
    members=get_admin_users(admin_id)
    rows=[]
    for m in members:
        account=get_user_by_id(m['user_id'])
        if keyword.lower() not in f"{m['name']} {m['department']} {account['username']}".lower(): continue
        rows.append({"ID":m['user_id'],"아이디":account['username'],"이름":m['name'],"학교":m['school'],"학과":m['department'],"인증":m['verified'],"이용 정지":m['is_banned']})
    st.caption(f"검색 결과 {len(rows)}명 / 전체 {len(members)}명")
    st.dataframe(rows,use_container_width=True,hide_index=True)
    if rows:
        target=st.selectbox("관리할 회원",[r['ID'] for r in rows],format_func=lambda uid: next(r['아이디']+' · '+r['이름'] for r in rows if r['ID']==uid))
        banned=get_user_by_id(target)['is_banned']
        if st.button("이용 정지 해제" if banned else "이용 정지",type="primary"):
            set_banned(admin_id,target,not banned)
            st.rerun()

def render_admin_page(admin_id):
    """관리자 로그인 후 호출하는 진입점."""
    if not is_admin(admin_id):
        st.error('관리자 권한이 필요합니다.')
        return
    st.subheader('관리자 페이지')
    message = st.session_state.pop('admin_flash', None)
    if message:
        st.success(message)
    if st.button('목록 새로고침', key='admin_refresh'):
        st.rerun()
    choice = st.radio('관리 기능', ['증명서 인증 관리', '서비스 회원 관리', '신고 관리'], horizontal=True)
    if choice == '증명서 인증 관리':
        render_certificate_management(admin_id)
    elif choice == '서비스 회원 관리':
        render_service_management(admin_id)
    else:
        render_reports(admin_id)

def render_reports(admin_id):
    records=list_reports(admin_id)
    st.subheader('참가자 신고 관리')
    if not records: st.info('접수된 신고가 없습니다.')
    for r in records:
        with st.container(border=True):
            st.write(f"#{r['id']} · {r['room_title']} · {r['status']}")
            st.write(f"신고자: {r['reporter_id']} / 대상: {r['target_id']}")
            st.write(r['reason'])
            if r['status']=='pending':
                a,b=st.columns(2)
                if a.button('처리 완료',key=f"resolve_{r['id']}"):
                    resolve_report(admin_id,r['id'],'resolved'); st.rerun()
                if b.button('반려',key=f"dismiss_{r['id']}"):
                    resolve_report(admin_id,r['id'],'dismissed'); st.rerun()

def profile_page():
    u=user()
    st.subheader('개인정보 및 선호도 입력')
    st.markdown('#### 1. 기본 인적사항')
    a,b=st.columns(2)
    name=a.text_input('이름',value=u['name'],disabled=True) # 인증 정보와 동일하게 유지
    department=b.text_input('학과',value=u['department'],disabled=True)
    hobby=st.text_input('취미',value=u.get('hobby',''))
    st.markdown('#### 2. 요일별 수업 시간표 (09:00 ~ 18:00)')
    st.caption('수업이 있는 시간만 선택하세요. 선택하지 않은 시간은 공강입니다.')
    if 'profile_slots' not in st.session_state:
        st.session_state.profile_slots={d:set(u.get('weekly_selected_slots',{}).get(d,[])) if u.get('schedule_mode')=='classes' else {s.code for s in SLOTS if u.get('profile_complete') and not any(a<=s.start_time and s.end_time<=b for a,b in u.get('free_time',{}).get(d,[]))} for d in WEEKDAYS} #기존 공강 저장 방식과 호환
    selected=st.session_state.profile_slots
    day=st.radio('요일',WEEKDAYS,horizontal=True,key='profile_day')
    for start in range(0,len(SLOTS),6):
        cols=st.columns(6)
        for col,s in zip(cols,SLOTS[start:start+6]):
            if col.button(f'{s.code} · {s.start_time}~{s.end_time}',key=f'prof_{day}_{s.code}',type='primary' if s.code in selected[day] else 'secondary',use_container_width=True):
                selected[day].symmetric_difference_update({s.code}) # 시간 슬롯 토글
                st.rerun()
    st.caption(' / '.join(f'{d}: {len(selected[d])}개' for d in WEEKDAYS))
    st.markdown('#### 3. 활동 선호도 (1~5점)')
    scores={a:st.radio(a,range(1,6),index=u.get('preferences',{}).get(a,3)-1,horizontal=True,key=f'pref_{a}') for a in ACTIVITIES}
    st.markdown('#### 4. 함께할 인원 선호도')
    people=st.radio('선호 총 인원 (본인 포함)',range(1,6),index=u.get('preferred_people',3)-1,horizontal=True)
    if st.button('저장하고 매칭 시작',type='primary'):
        try:
            save_profile(u['user_id'],name,department,hobby,selected,scores,people)
            st.session_state.tab='timetable'
            st.session_state.slot_selection=None #수업 수정 후 이전 공강 선택 초기화
            st.session_state.pop('profile_slots',None)
            navigate('home')
        except (ValueError,PermissionError) as error: st.error(str(error))
    if st.button('로그아웃',key='profile_logout'): logout()


drag_grid=components.declare_component("campusmate_drag_grid",path=str(Path(__file__).parent / "timetable_component")) #브라우저 드래그 이벤트를 Streamlit으로 전달

def timetable_page():
    uid=st.session_state.user_id
    st.subheader('주간 시간표 매칭')
    week=st.session_state.week_start
    prev, label, nxt=st.columns([1,4,1])
    if prev.button('← 이전 주'):
        st.session_state.week_start=week-timedelta(days=7)
        st.session_state.slot_selection=None
        st.rerun()
    label.markdown(f'**{week:%Y.%m.%d} ~ {week+timedelta(days=4):%m.%d}**')
    if nxt.button('다음 주 →'):
        st.session_state.week_start=week+timedelta(days=7)
        st.session_state.slot_selection=None
        st.rerun()
    dates={d:week+timedelta(days=i) for i,d in enumerate(WEEKDAYS)}
    st.caption('파란색: 수업/사용 불가 · 초록색: 참가 활동 · 흰색: 공강 · 보라색: 선택한 공강')
    st.markdown('''<style>div[class*="st-key-class_cell_"] button{background:#dbeafe!important;color:#31538b!important;opacity:1!important} div[class*="st-key-activity_cell_"] button{background:#dcfce7!important;color:#166534!important}</style>''',unsafe_allow_html=True)
    selection=st.session_state.slot_selection
    my_rooms=[r for r in ROOMS if uid in r['member_ids']]
    if my_rooms:
        with st.expander('내 생성·참가 방 (마감 포함)'):
            for r in my_rooms:
                if st.button(f"{r['date']} · {r['title']}",key=f"tt_my_{r['id']}"): navigate('room',r['id'])
    grid=[]
    for i,slot in enumerate(SLOTS):
        row=[]
        for d in WEEKDAYS:
            status,joined=cell(uid,d,slot,dates[d].isoformat())
            row.append(dict(status=status,title=joined[0]['title'] if joined else '',room_id=joined[0]['id'] if joined else None))
        grid.append(row)
    event=drag_grid(days=[f'{d}요일 {dates[d]:%m.%d}' for d in WEEKDAYS],slots=[f'{s.start_time}–{s.end_time}' for s in SLOTS],grid=grid,selection=list(selection) if selection else None,week=week.isoformat(),key=f"drag_{uid}_{week}_{st.session_state.get('grid_nonce',0)}",default=None)
    if event and event.get('week')==week.isoformat() and event.get('id')!=st.session_state.get('last_grid_event'):
        st.session_state.last_grid_event=event.get('id') #같은 컴포넌트 이벤트를 재처리하지 않음
        if event.get('action')=='room':
            r=find_room(event.get('room_id'))
            if r and uid in r['member_ids']: navigate('room',r['id'])
        elif event.get('action')=='select':
            d,a,b=event.get('day'),event.get('first'),event.get('last')
            if d in WEEKDAYS and isinstance(a,int) and isinstance(b,int) and valid_range(uid,d,a,b,dates[d].isoformat()):
                st.session_state.slot_selection=(d,a,b) # 시작/종료 클릭으로 연속 범위 선택 및 드래그 선택
                st.rerun()
    st.caption('같은 요일의 공강 칸을 드래그하거나 한 칸을 클릭하세요. 참가 활동을 클릭하면 해당 방으로 이동합니다.')
    if selection:
        d,a,b=selection
        if not valid_range(uid,d,a,b,dates[d].isoformat()):
            st.session_state.slot_selection=None
            st.rerun()
        preset=(d,SLOTS[a].start_time,SLOTS[b].end_time,dates[d])
        st.markdown(f'**선택 시간: {d}요일 {preset[1]} ~ {preset[2]}**')
        x,y=st.columns(2)
        if x.button('＋ 방 생성',type='primary',key='tt_create'): open_create(preset)
        if y.button('선택 해제',key='tt_clear'): 
            st.session_state.slot_selection=None
            st.session_state.grid_nonce=st.session_state.get('grid_nonce',0)+1
            st.rerun()
        q=st.text_input('선택한 공강의 매칭방 검색',key='tt_query')
        results=timetable_search(uid,d,a,b,q,dates[d].isoformat()) # 매칭방 화면과 동일한 검색 함수 사용
        st.markdown(f'**방 찾기 · {len(results)}개**')
        for r in results: room_card(r)
        if not results: st.info('해당 시간대에 모집 중인 방이 없습니다.')


def run_friend_action(action, target):
    try:
        friend_action(st.session_state.user_id, action, target) #현재 로그인한 사용자 권한으로 실행
    except (ValueError, PermissionError) as error:
        st.error(str(error))
        return
    messages = {'send':'친구 요청을 보냈습니다.', 'accept':'친구 요청을 수락했습니다.', 'reject':'친구 요청을 거절했습니다.', 'cancel':'친구 요청을 취소했습니다.', 'remove':'친구를 삭제했습니다.', 'block':'사용자를 차단했습니다.', 'unblock':'차단을 해제했습니다.'}
    flash(messages[action])
    st.rerun()


def friend_card(person, view, section):
    target = person['user_id']
    with st.container(border=True):
        st.write(person['name']) #사용자의 이름 및 공개 프로필 정보 표시
        st.caption(f"{person['username']} · {person['department']}" + ('' if person['available'] else ' · 이용 불가'))
        if person.get('rooms'): st.caption('같은 방: ' + ', '.join(person['rooms']))
        if section == 'blocked': actions = [('unblock','차단 해제')]
        elif section == 'received': actions = [('accept','수락'),('reject','거절'),('block','차단')]
        elif section == 'sent': actions = [('cancel','요청 취소'),('block','차단')]
        elif section == 'friends': actions = [('remove','친구 삭제'),('block','차단')]
        elif target in view['friend_ids']:
            st.caption('이미 친구입니다.')
            actions = [('block','차단')]
        elif target in view['sent_ids']:
            st.caption('친구 요청을 보낸 상태입니다.')
            actions = [('cancel','요청 취소'),('block','차단')]
        elif target in view['received_ids']:
            st.caption('받은 친구 요청이 있습니다.')
            actions = [('accept','수락'),('reject','거절'),('block','차단')]
        else: actions = [('send','친구 요청'),('block','차단')]
        for col,(action,label) in zip(st.columns(len(actions)),actions):
            if col.button(label,key=f'friend_{section}_{target}_{action}',type='primary' if action in ('send','accept') else 'secondary',disabled=not person['available'] and action in ('send','accept'),use_container_width=True):
                run_friend_action(action,target)


def friends_page():
    st.subheader('친구 관리')
    st.caption('전체 회원을 검색하거나 같은 매칭방의 참가자를 친구로 추가하세요.')
    if st.button('← 매칭 화면',key='friends_back'): navigate('home')
    if st.button('목록 새로고침',key='friends_refresh'): st.rerun() #다른 세션의 요청 변경을 확인
    keyword = st.text_input('사용자 검색',placeholder='이름, 아이디 또는 학과',key='friend_keyword')
    view = friend_view(st.session_state.user_id,keyword)
    labels = {'search':'전체 사용자','recommended':'같은 방 추천','friends':f"친구 ({len(view['friends'])})",'received':f"받은 요청 ({len(view['received'])})",'sent':f"보낸 요청 ({len(view['sent'])})",'blocked':f"차단 ({len(view['blocked'])})"}
    section = st.radio('친구 관리 메뉴',list(labels),format_func=lambda value: labels[value],horizontal=True,key='friend_section',label_visibility='collapsed') #동작 후에도 선택한 메뉴 유지
    empty = {'search':'검색 결과가 없습니다.','recommended':'새로 추천할 같은 방 참가자가 없습니다.','friends':'등록된 친구가 없습니다.','received':'받은 요청이 없습니다.','sent':'보낸 요청이 없습니다.','blocked':'차단한 사용자가 없습니다.'}
    people = view[section]
    if section == 'blocked': st.caption('차단하면 친구 관계 및 대기 중인 요청이 삭제됩니다. 해제해도 자동 복구되지 않습니다.')
    if not people: st.info(empty[section])
    if section == 'search': #전체 회원 검색 결과는 페이지당 15명 표시
        st.caption(f'검색 결과 {len(people)}명')
        pages = max(1,(len(people)+14)//15)
        page_no = st.selectbox('검색 결과 페이지',range(1,pages+1),key=f'friend_search_page_{pages}') if pages>1 else 1
        people = people[(page_no-1)*15:page_no*15]
    for person in people: friend_card(person,view,section)


def main():
    init_state()
    header()
    page=st.session_state.page
    uid=st.session_state.user_id
    if page in ('login','register'):
        a,b,c=st.columns([1,2,1])
        with b: (login_page if page=='login' else register_page)()
        return
    if page=='admin':
        if not is_admin(uid): logout()
        show_flash()
        render_admin_page(uid)
        if st.button('로그아웃',key='admin_logout'): logout()
        return
    if not can_use_service(uid): logout()
    if page=='profile' or not user().get('profile_complete'):
        show_flash()
        profile_page()
        return
    a,b,f,space,c,d=st.columns([1.3,1.3,1.1,.6,1,1],gap='small')
    for col,tab,label in ((a,'timetable','시간표 매칭'),(b,'rooms','매칭방 매칭')):
        if col.button(label,type='primary' if page!='friends' and st.session_state.tab==tab else 'secondary',key=f'nav_{tab}',use_container_width=True):
            st.session_state.tab=tab
            navigate('home')
    if f.button('친구 관리',type='primary' if page=='friends' else 'secondary',key='nav_friends',use_container_width=True): navigate('friends')
    if c.button('프로필',key='nav_profile'): navigate('profile')
    if d.button('로그아웃',key='nav_logout'): logout()
    show_flash()
    if page=='room': room_page()
    elif page=='create': create_page()
    elif page=='friends': friends_page()
    elif st.session_state.tab=='timetable': timetable_page()
    else: home_page()

if __name__=='__main__': main()
