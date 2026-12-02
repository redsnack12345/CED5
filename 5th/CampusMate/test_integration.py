import unittest
from unittest.mock import patch
from datetime import date,timedelta
from auth import login, register, get_admin_users
from data import ROOMS,users,get_user_by_id
from verification import review_certificate,check_certificate
from user_data import ACTIVITIES,DAYS
from profile_service import save_profile,SLOTS
from room_service import act, create_room, query_rooms, find_room, room_closed
from timetable import timetable_search,cell
from admin_service import set_banned

class IntegrationTests(unittest.TestCase):
    def test_end_to_end(self):
        self.assertEqual(len(ROOMS),100)
        self.assertEqual(len([u for u in users if u.startswith('user')]),100)
        self.assertEqual(len({r['owner_id'] for r in ROOMS}),100)
        for r in ROOMS:
            self.assertEqual(r['people'],len(set(r['member_ids'])))
            self.assertTrue(r['owner_id'] in r['member_ids'])
            self.assertTrue(all(get_user_by_id(i) for i in r['member_ids']))
        u=login('test','test'); a=login('admin','admin'); v=login('user001','demo1234')
        self.assertTrue(u['success']); self.assertEqual(u['next_page'],'profile')
        self.assertEqual(a['next_page'],'admin'); self.assertTrue(v['success'])
        self.assertFalse(login('test','wrong')['success'])
        uid,aid,vid=u['user_id'],a['user_id'],v['user_id']
        profile=get_user_by_id(uid)
        save_profile(uid,profile['name'],profile['department'],'농구',{d:[s.code for s in SLOTS] for d in DAYS},{x:3 for x in ACTIVITIES},4)
        day='월'; monday=date.today()-timedelta(days=date.today().weekday()); ds=monday.isoformat()
        self.assertEqual(cell(uid,day,SLOTS[0],ds)[0],'free')
        q=query_rooms(uid,'농구',(day,'09:00','18:00'),open_only=True,activity_date=ds)
        self.assertEqual(q,timetable_search(uid,day,0,17,'농구',ds))
        self.assertTrue(q)
        r=create_room(uid,'통합테스트 농구','운동',day,'09:00','10:00',3,activity_date=ds)
        try:
            self.assertIs(find_room(r['id']),r)
            self.assertIn(r,query_rooms(uid,'통합테스트'))
            self.assertEqual(cell(uid,day,SLOTS[0],ds)[0],'activity')
            with self.assertRaises(ValueError): create_room(uid,'중복','운동',day,'10:00','11:00',3)
            act(vid,r['id'],'join'); self.assertEqual(r['people'],2)
            with self.assertRaises(PermissionError): act(vid,r['id'],'kick',uid)
            act(uid,r['id'],'close'); self.assertTrue(room_closed(r)); self.assertIs(find_room(r['id']),r)
            act(vid,r['id'],'chat',text='마감 후 채팅'); self.assertEqual(len(r['chats']),1)
            self.assertNotIn(r,query_rooms(vid,'통합테스트',open_only=True))
            act(uid,r['id'],'kick',vid); self.assertEqual(r['people'],1)
            with self.assertRaises(ValueError): act(vid,r['id'],'chat',text='강퇴 후 채팅')
            with self.assertRaises(ValueError): act(vid,r['id'],'join')
            self.assertTrue(get_admin_users(aid))
            with self.assertRaises(PermissionError): set_banned(vid,uid,True)
            set_banned(aid,vid,True); self.assertFalse(login('user001','demo1234')['success'])
            set_banned(aid,vid,False); self.assertTrue(login('user001','demo1234')['success'])
        finally:
            act(uid,r['id'],'delete')
        self.assertIsNone(find_room(r['id']))
        text='재학증명서 경북대학교 컴퓨터학부 통합테스트'
        self.assertTrue(check_certificate(text,'통합테스트','경북대학교','컴퓨터학부')['matched'])
        with patch('auth.extract_pdf_text',return_value=text):
            result=register('integration_test','test1234','test1234','통합테스트','컴퓨터학부','경북대학교',b'%PDF-demo')
        self.assertTrue(result['success']); self.assertEqual(result['next_page'],'login')
        self.assertFalse(login('integration_test','test1234')['success'])
        self.assertTrue(review_certificate(aid,result['user_id'],True)['success'])
        self.assertEqual(login('integration_test','test1234')['next_page'],'profile')

if __name__=='__main__': unittest.main(verbosity=2)
