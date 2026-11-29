# admin_ui.py: 서비스 관리자 전용 화면 (Streamlit)
import streamlit as st
from auth import is_admin, get_public_user
from verification import get_verification_requests, review_certificate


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
    """관리 담당 조원과 연결할 함수. 현재는 미구현 상태를 표시한다."""
    if not is_admin(admin_id):
        st.error('관리자 권한이 필요합니다.')
        return
    # 통합 시 이 함수의 본문을 조원의 Streamlit 관리자 UI 호출로 교체한다.
    # 예: from service_admin_ui import render_service_admin
    #     render_service_admin(admin_id)
    # 회원 목록: auth.get_admin_users(admin_id)
    # 공통 식별자: user_id(int), 서비스 제재 상태: is_banned(bool)
    st.subheader('서비스 회원 관리')
    st.info('관리 담당 조원의 코드가 완성되면 이 화면에 연결할 예정입니다.')
    st.write('연결 예정: 전체 사용자 목록, 신고 건수, 경고, 제재')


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
    choice = st.radio('관리 기능', ['증명서 인증 관리', '서비스 회원 관리'], horizontal=True)
    if choice == '증명서 인증 관리':
        render_certificate_management(admin_id)
    else:
        render_service_management(admin_id)
