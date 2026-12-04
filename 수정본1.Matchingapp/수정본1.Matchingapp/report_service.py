from datetime import datetime
from data import reports, data_lock, is_admin, get_user_by_id
from room_service import require, find_room

def submit_report(uid,rid,target,reason):
    with data_lock:
        require(uid)
        r=find_room(rid)
        if not r or uid not in r['member_ids'] or target not in r['member_ids'] or uid==target: raise ValueError('같은 방의 다른 참가자만 신고할 수 있습니다.')
        reason=reason.strip()
        if not reason or len(reason)>500: raise ValueError('신고 사유를 1~500자로 입력하세요.')
        if any(x['room_id']==rid and x['reporter_id']==uid and x['target_id']==target and x['status']=='pending' for x in reports): raise ValueError('이미 접수된 신고가 있습니다.')
        reports.append(dict(id=len(reports)+1,room_id=rid,room_title=r['title'],reporter_id=uid,target_id=target,reason=reason,status='pending',time=datetime.now().isoformat(timespec='minutes'))) #신고 내용은 관리자만 열람

def list_reports(actor):
    with data_lock:
        if not is_admin(actor): raise PermissionError('관리자 권한이 필요합니다.')
        return [dict(r) for r in reports]

def resolve_report(actor,rid,status):
    with data_lock:
        if not is_admin(actor): raise PermissionError('관리자 권한이 필요합니다.')
        if status not in ('resolved','dismissed'): raise ValueError('잘못된 처리 상태입니다.')
        r=next((r for r in reports if r['id']==rid),None)
        if not r or r['status']!='pending': raise ValueError('처리할 신고가 없습니다.')
        r['status']=status #신고 처리와 계정 정지는 별도로 관리
