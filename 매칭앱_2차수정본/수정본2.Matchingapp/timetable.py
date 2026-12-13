from profile_service import SLOTS
from data import ROOMS,get_user_by_id
from matching_cmd_ngram_chat import to_minutes
from room_service import query_rooms

def cell(uid,day,slot,activity_date=None):
    joined=[r for r in ROOMS if uid in r['member_ids'] and r['day']==day and (not activity_date or r['date']==activity_date) and r['start']<slot.end_time and slot.start_time<r['end']]
    if joined: return 'activity',joined
    u=get_user_by_id(uid)
    free=any(a<=slot.start_time and slot.end_time<=b for a,b in u.get('free_time',{}).get(day,[]))
    return ('free' if free else 'class'),[]

def valid_range(uid,day,first,last,activity_date=None):
    if not 0<=first<=last<len(SLOTS): return False
    return all(cell(uid,day,s,activity_date)[0]=='free' for s in SLOTS[first:last+1])

def timetable_search(uid,day,first,last,keyword='',activity_date=None):
    if not valid_range(uid,day,first,last,activity_date): raise ValueError('연속된 공강만 선택하세요.')
    return query_rooms(uid,keyword,(day,SLOTS[first].start_time,SLOTS[last].end_time),open_only=True,activity_date=activity_date)
