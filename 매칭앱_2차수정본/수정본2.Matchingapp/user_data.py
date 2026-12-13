# 임시 사용자 100명 (테스트/관리자 계정은 별도)
import random
from itertools import count
from threading import RLock
users = {} # 인증 및 프로필 공통 저장소
verification_requests = {}
reports = [] #신고 기록은 서버 메모리에 보관
user_id_counter = count(1)
data_lock = RLock()
ACTIVITIES = ('운동','식사','게임','담화','공부','술','문화활동')
DAYS = ('월','화','수','목','금','토','일')

def get_user_by_id(user_id):
    with data_lock:
        return next((u for u in users.values() if u['user_id']==user_id), None)

def is_admin(user_id):
    u=get_user_by_id(user_id)
    return bool(u and u['role']=='admin' and not u['is_banned'])

def seed_users(create_user, hash_password):
    import secrets
    rng=random.Random(42)
    for i in range(1,101):
        username=f'user{i:03d}'
        if username in users: continue
        salt=secrets.token_bytes(16)
        uid=next(user_id_counter)
        users[username]=dict(user_id=uid,username=username,name=f'{["김","이","박","최","정","강","윤","한","오","서"][i%10]}{["민수","서연","현우","유진","지민","서준","수빈","민재","지우","도윤"][((i-1)//10)]}',department=['컴퓨터학부','전자공학과','경영학과','기계공학과'][i%4],school='경북대학교',role='user',verified=True,is_banned=False,salt=salt,iterations=600000,password_hash=hash_password('demo1234',salt),preferences={a:rng.randint(1,5) for a in ACTIVITIES},preferred_people=rng.randint(2,5),free_time={d:[('09:00','18:00')] for d in DAYS},profile_complete=True,hobby='')

friend_pairs = set() #서로 친구인 사용자 ID 쌍
friend_requests = set() #보낸 사람과 받은 사람 ID 쌍
user_blocks = set() #차단한 사람과 차단된 사람 ID 쌍
