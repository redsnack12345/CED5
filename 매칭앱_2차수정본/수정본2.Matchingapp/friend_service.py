"""공통 사용자/매칭방 데이터를 기존 FriendManager와 연결합니다."""
from auth import can_use_service, get_all_users
from data import ROOMS, users, data_lock
from friend import FriendManager
from user_data import friend_pairs, friend_requests, user_blocks


def _manager(uid):
    if not can_use_service(uid):
        raise PermissionError('일반 회원 이용 권한이 필요합니다.')
    manager = FriendManager({u['user_id']: u['name'] for u in users.values() if u['role'] == 'user'}) #신규 가입자와 이름 변경을 매번 반영
    manager.friends = friend_pairs #세션 간 공유되는 친구 관계
    manager.requests = friend_requests
    manager.blocks = user_blocks
    return manager


def _public(uid, manager, eligible):
    u = next((u for u in users.values() if u['user_id'] == uid), None)
    return dict(user_id=uid, name=manager.users[uid], username=u['username'], department=u['department'], available=uid in eligible)


def friend_view(uid, keyword=''):
    with data_lock:
        manager = _manager(uid)
        eligible = get_all_users()
        key = keyword.strip().casefold()
        def public(target): return _public(target, manager, eligible)
        def available(target): return target in eligible and not manager._is_blocked_either_way(uid, target)
        friends = manager.get_friends(uid)
        sent = [r['user_id'] for r in manager.get_sent_requests(uid)]
        received = [r['user_id'] for r in manager.get_received_requests(uid)]
        blocked = manager.get_blocked_users(uid)
        search = []
        for r in manager.search_users(uid): #기존 전체 사용자 검색 활용
            target = r['user_id']
            if not available(target): continue
            p = public(target)
            if not key or any(key in str(p[f]).casefold() for f in ('name','username','department','user_id')):
                search.append(p)
        recommended = {}
        for room in ROOMS:
            if uid not in room['member_ids']: continue #실제 참가한 방만 추천 대상으로 사용
            for r in manager.get_room_recommendations(uid, {'owner_id':room['owner_id'],'participants':room['member_ids']}):
                target = r['user_id']
                if not available(target) or target in friends or target in sent or target in received: continue
                if target not in recommended: recommended[target] = dict(public(target), rooms=[])
                recommended[target]['rooms'].append(room['title']) #여러 방에서 만난 사용자는 한 번만 출력
        return dict(search=search, recommended=list(recommended.values()), friends=[public(t) for t in friends], sent=[public(t) for t in sent], received=[public(t) for t in received], blocked=[public(t) for t in blocked], friend_ids=set(friends), sent_ids=set(sent), received_ids=set(received))


def friend_action(uid, action, target):
    with data_lock:
        manager = _manager(uid)
        actions = {'send':manager.send_friend_request, 'accept':manager.accept_friend_request, 'reject':manager.reject_friend_request, 'cancel':manager.cancel_friend_request, 'remove':manager.remove_friend, 'block':manager.block_user, 'unblock':manager.unblock_user}
        if action not in actions: raise ValueError('지원하지 않는 친구 관리 동작입니다.')
        if action in ('send','accept') and not can_use_service(target): raise ValueError('현재 이용할 수 없는 회원입니다.')
        result = actions[action](uid, target) #검사와 변경을 동일한 잠금 안에서 실행
        if result == 'incoming_request_exists': raise ValueError('상대방의 요청이 있습니다. 받은 요청에서 수락하세요.')
        return result


def blocked_chat_ids(uid):
    with data_lock:
        manager = _manager(uid)
        return {target for target in manager.users if manager._is_blocked_either_way(uid,target)} #차단 관계의 채팅은 화면에서 숨김
