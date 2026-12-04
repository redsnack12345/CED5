from datetime import datetime, date, timedelta
from data import ROOMS, data_lock, get_user_by_id
from auth import can_use_service
from participant import kick_participant
from matching_cmd_ngram_chat import filter_by_time, search_rooms, sort_rooms, to_minutes
from user_data import ACTIVITIES,DAYS
from itertools import count
ids=count(max(r['id'] for r in ROOMS)+1)

def find_room(rid): return next((r for r in ROOMS if r['id']==rid),None)
def owned_room(uid): return next((r for r in ROOMS if r['owner_id']==uid),None) #기존 호출 호환용
def overlapping_owned_room(uid,activity_date,start,end):
    return next((r for r in ROOMS if r['owner_id']==uid and r['date']==activity_date and r['start']<end and start<r['end']),None) #동일 시간 중복 생성만 제한
def room_closed(r): return r['closed'] or r['people']>=r['capacity'] #수동 마감 또는 정원 도달 여부 확인

def require(uid):
    if not can_use_service(uid) or not get_user_by_id(uid).get('profile_complete'): raise PermissionError('프로필 등록 및 이용 권한이 필요합니다.')

def query_rooms(uid,keyword='',condition=None,mode=None,open_only=False, activity_date=None):
    require(uid)
    with data_lock:
        result=[r for r in ROOMS if not open_only or not room_closed(r)]
        if activity_date: result=[r for r in result if r["date"]==activity_date]
        if condition: result=filter_by_time(result,*condition)
        result=search_rooms(result,keyword,get_user_by_id(uid)) # 두 화면 공통 N-gram 검색
        return sort_rooms(result,mode,get_user_by_id(uid))

def create_room(uid,title,activity,day,start,end,capacity,location='',notes='',activity_date=None):
    with data_lock:
        require(uid)
        if not title.strip() or activity not in ACTIVITIES or day not in DAYS or not 0<=to_minutes(start)<to_minutes(end)<=1439 or not 1<=capacity<=100: raise ValueError('방 정보를 확인하세요.')
        if activity_date is None:
            today=date.today(); activity_date=(today+timedelta(days=(DAYS.index(day)-today.weekday())%7)).isoformat()
        if DAYS[date.fromisoformat(activity_date).weekday()]!=day: raise ValueError('날짜와 요일이 일치하지 않습니다.')
        if overlapping_owned_room(uid,activity_date,start,end): raise ValueError('같은 시간에 이미 생성한 방이 있습니다.') #다른 시간에는 새 방 생성 가능
        r=dict(date=activity_date,id=next(ids),title=title.strip(),activity=activity,day=day,start=start,end=end,capacity=capacity,people=1,owner_id=uid,member_ids=[uid],closed=False,chats=[],location=location.strip(),notes=notes.strip(),kicked_ids=[])
        ROOMS.append(r) #기존 room리스트에 추가
        return r

def act(uid,rid,action,target=None,text=''):
    with data_lock:
        require(uid)
        r=find_room(rid)
        if r is None: raise ValueError('방이 삭제되었습니다.')
        owner=uid==r['owner_id']; member=uid in r['member_ids']
        if action=='join':
            if member or room_closed(r) or uid in r['kicked_ids']: raise ValueError('참가할 수 없는 방입니다.')
            r['member_ids'].append(uid) #참가자 ID 추가
        elif action=='leave':
            if owner or not member: raise ValueError('퇴장할 수 없습니다.')
            r['member_ids'].remove(uid) #참가자 ID 삭제
        elif action in ('close','delete','kick'):
            if not owner: raise PermissionError('방장 권한이 필요합니다.')
            if action=='close': r['closed']=True #마감은 방 삭제가 아닌 모집 상태 변경
            elif action=='delete': ROOMS.remove(r); return
            else:
                kick_participant({'owner_id':r['owner_id'],'participants':r['member_ids']},uid,target) # 기존 강퇴 알고리즘 사용
                r['kicked_ids'].append(target)
        elif action=='chat':
            if not member or not text.strip() or len(text)>500: raise ValueError('메시지 또는 참가 상태를 확인하세요.')
            r['chats'].append(dict(user_id=uid,name=get_user_by_id(uid)['name'],text=text.strip(),time=datetime.now().strftime('%H:%M')))
        else: raise ValueError('지원하지 않는 동작입니다.')
        r['people']=len(r['member_ids']) #참가자 목록 기준 인원수 갱신
