# auth.py: 사용자 인증 핵심 로직. 화면 입력 및 출력은 별도 모듈에서 담당한다.
import hashlib  # PBKDF2-HMAC-SHA256 연산
import secrets  # 암호학적으로 안전한 무작위 Salt 생성
import hmac     # 해시 결과를 비교할 때 시간 차이 노출을 줄이는 함수 제공
from data import (
    users, user_id_counter, get_user_by_id, data_lock, is_admin,
    verification_requests,
)
from verification import (
    find_school, extract_pdf_text, check_certificate, MAX_PDF_BYTES,
)

ITERATIONS = 600_000  # PBKDF2 반복 횟수
MIN_PASSWORD_LENGTH = 8  # 일반 회원가입에 적용
RESERVED_IDS = {'test', 'admin'}  # 로컬 시연용 사전 생성 계정


def check_membership(choice):
    """입력: 기존 회원 여부(bool). 반환: 화면 식별자(str) 또는 정수 0."""
    # 사용자 스스로 회원 여부를 선택하는 단계이며 실제 계정 검사는 아니다.
    if choice is True:
        return 'login'
    if choice is False:
        return 'register'
    return 0


def check_id(username):
    """입력: 아이디(str). 반환: 사용 가능한 아이디인지 여부(bool)."""
    username = username.strip()
    return bool(username) and username.casefold() not in RESERVED_IDS and username not in users


def check_password(password):
    """입력: 비밀번호(str). 반환: 최소 길이 충족 여부(bool)."""
    return len(password) >= MIN_PASSWORD_LENGTH


def hash_password(password, salt, iterations=ITERATIONS):
    """비밀번호(str), Salt(bytes), 반복 횟수(int)를 받아 32바이트 결과를 반환한다."""
    # 로그인할 때는 새로운 Salt가 아니라 회원가입 당시의 Salt와 반복 횟수를 사용한다.
    return hashlib.pbkdf2_hmac(
        'sha256',                  # HMAC에 사용하는 해시함수
        password.encode('utf-8'),  # Python 문자열을 바이트로 변환
        salt,                      # 회원마다 생성한 무작위 값
        iterations,                # 추측 공격에 필요한 연산 비용을 높인다.
        dklen=32                   # 결과 길이: 256비트
    )


def result(success, message, user_id=None, next_page=None):
    """UI에 전달할 공통 반환값(dict). 비밀번호 관련 비밀 정보는 제외한다."""
    return {'success': success, 'message': message,
            'user_id': user_id, 'next_page': next_page}


def register(username, password, confirm, name, department, school, pdf_data=None):
    """가입 정보와 PDF를 검사하고 관리자 승인 대기 계정을 생성한다."""
    # 비밀번호를 제외한 회원 정보의 앞뒤 공백을 제거한다.
    username, name, department = username.strip(), name.strip(), department.strip()
    if not all([username, password, name, department, school.strip()]):
        return result(False, '모든 정보를 입력하세요.')
    if username.casefold() in RESERVED_IDS:
        return result(False, '이미 존재하거나 예약된 아이디입니다.')
    if not check_password(password):
        return result(False, f'비밀번호는 {MIN_PASSWORD_LENGTH}자 이상이어야 합니다.')
    if password != confirm:
        return result(False, '비밀번호가 일치하지 않습니다.')

    school = find_school(school)
    if school == 0:
        return result(False, '학교를 정확하게 입력하세요.')

    # 회원가입 단계에서 기존 PDF 텍스트 검사 알고리즘을 사용한다.
    if not isinstance(pdf_data, bytes) or not pdf_data:
        return result(False, '재학·등록증명서 PDF를 제출하세요.')
    if len(pdf_data) > MAX_PDF_BYTES:
        return result(False, 'PDF는 5 MiB 이하여야 합니다.')
    try:
        text = extract_pdf_text(pdf_data)
    except ImportError:
        return result(False, 'pypdf를 설치하세요.')
    except ValueError as error:
        return result(False, str(error))
    except Exception:
        return result(False, 'PDF를 읽을 수 없습니다.')

    check = check_certificate(text, name, school, department)
    if not check['matched']:
        return result(False, '증명서 정보 불일치: ' + ', '.join(check['missing']))

    # 계정과 증명서 요청을 같은 잠금 안에서 저장한다.
    # 승인 전에는 verified=False이므로 로그인과 매칭이 불가능하다.
    with data_lock:
        existing = users.get(username)
        if existing is None:
            user_id = _create_user(username, password, name, department, school)
        else:
            # 반려된 가입 신청만 동일한 계정 정보로 재제출할 수 있다.
            user_id = existing['user_id']
            request = verification_requests.get(user_id)
            if (existing['role'] != 'user' or existing['verified']
                    or existing['is_banned'] or request is None
                    or request['status'] != 'rejected'):
                return result(False, '이미 등록된 아이디이거나 승인 대기 중입니다.')
            new_hash = hash_password(password, existing['salt'], existing['iterations'])
            if (not hmac.compare_digest(new_hash, existing['password_hash'])
                    or name != existing['name'] or department != existing['department']
                    or school != existing['school']):
                return result(False, '기존 회원 정보가 일치하지 않습니다.')

        # 기존 verification.py 및 admin_ui.py와 동일한 데이터 형식을 유지한다.
        verification_requests[user_id] = {
            'pdf_bytes': pdf_data, 'check_result': check, 'status': 'pending',
            'reviewed_by': None, 'reason': ''
        }
    return result(True, '가입 신청 완료. 관리자 승인 후 로그인할 수 있습니다.',
                  user_id, 'login')


def _create_user(username, password, name, department, school, role='user', verified=False):
    """내부 계정 생성 함수. 호출자는 data_lock을 획득한 상태여야 한다."""
    # 비밀번호 원문을 저장하지 않고 계정마다 별도의 Salt를 발급한다.
    salt = secrets.token_bytes(16)
    password_hash = hash_password(password, salt)
    user_id = next(user_id_counter)
    users[username] = {
        'user_id': user_id,
        'username': username,
        'password_hash': password_hash,
        'salt': salt,
        'iterations': ITERATIONS,
        'name': name,
        'department': department,
        'school': school,
        'verified': verified,
        'is_banned': False,
        'role': role
    }
    return user_id


def initialize_demo_accounts():
    """서버 시작 시 기본 계정 2개를 생성한다. 기존 계정은 덮어쓰지 않는다."""
    # 아래 공개된 비밀번호는 로컬 시연 전용이다. 실제 배포 시 제거해야 한다.
    # 일반 회원가입의 8자 제한은 그대로 유지한다.
    with data_lock:
        if 'test' not in users:
            _create_user('test', 'test', '테스트', '컴퓨터학부', '경북대학교',
                         role='user', verified=True)
        if 'admin' not in users:
            _create_user('admin', 'admin', '관리자', '', '',
                         role='admin', verified=False)


def login(username, password):
    """아이디와 비밀번호를 확인하고 UI용 결과(dict)를 반환한다."""
    user = users.get(username.strip())
    if user is None:
        return result(False, '아이디 또는 비밀번호 오류')
    # 기존 설정과 동일한 값으로 PBKDF2 연산을 수행한다.
    new_hash = hash_password(password, user['salt'], user['iterations'])
    # 비밀번호 원문 대신 계산된 결과끼리 비교한다.
    if not hmac.compare_digest(new_hash, user['password_hash']):
        return result(False, '아이디 또는 비밀번호 오류')
    if user['is_banned']:
        return result(False, '이용이 정지된 계정입니다.')
    # 관리자 계정은 학교 인증 대상이 아니다.
    if user['role'] == 'admin':
        return result(True, '로그인 성공', user['user_id'], 'admin')

    # 일반 회원은 증명서 승인 이후에만 로그인할 수 있다.
    with data_lock:
        if not user['verified']:
            request = verification_requests.get(user['user_id'])
            if request and request['status'] == 'rejected':
                return result(False, '증명서 반려: ' + request['reason']
                              + ' / 회원가입 화면에서 다시 제출하세요.')
            return result(False, '관리자 승인 대기 중입니다.')
        return result(True, '로그인 성공', user['user_id'], 'home' if user.get('profile_complete') else 'profile') #등록 완료 회원은 매칭 화면으로 이동


def can_use_service(user_id):
    """회원 존재, 학교 인증, 제재 상태를 확인하고 bool을 반환한다."""
    # 호출자는 현재 로그인한 사용자의 ID를 전달해야 한다.
    user = get_user_by_id(user_id)
    return bool(user and user['role'] == 'user' and user['verified'] and not user['is_banned'])


def get_public_user(user_id):
    """다른 모듈용 기본 정보(dict) 또는 None. 해시와 Salt는 반환하지 않는다."""
    user = get_user_by_id(user_id)
    if user is None:
        return None
    fields = ('user_id', 'name', 'school', 'department', 'verified', 'is_banned', 'role')
    return {field: user[field] for field in fields}


def get_all_users():
    """친구·매칭 모듈용: 이용 가능한 일반 회원의 {user_id: name}."""
    with data_lock:
        return {u['user_id']: u['name'] for u in users.values()
                if u['role'] == 'user' and u['verified'] and not u['is_banned']}


def get_admin_users(admin_id):
    """관리 모듈 연결용: 모든 일반 회원의 공개 정보. 관리자만 호출 가능."""
    with data_lock:
        if not is_admin(admin_id):
            raise PermissionError('관리자 권한이 필요합니다.')
        return [get_public_user(u['user_id']) for u in users.values() if u['role'] == 'user']


# 최초 import 시 실행한다. Streamlit rerun에도 중복 생성되지 않는다.
initialize_demo_accounts()

from user_data import seed_users
with data_lock:
    seed_users(_create_user, hash_password) # 예시 계정 100개 초기화
