from data import data_lock,get_user_by_id,is_admin
from auth import get_admin_users

def set_banned(actor,target,banned):
    with data_lock:
        if not is_admin(actor): raise PermissionError('관리자 권한이 필요합니다.')
        u=get_user_by_id(target)
        if not u or u['role']!='user': raise ValueError('일반 회원만 관리할 수 있습니다.')
        u['is_banned']=bool(banned)
