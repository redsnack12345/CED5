import unittest
from auth import login
from data import ROOMS, users
from friend_service import friend_view, friend_action, blocked_chat_ids
from user_data import friend_pairs, friend_requests, user_blocks


class FriendTests(unittest.TestCase):
    def setUp(self):
        self.a=users['user001']['user_id']; self.b=users['user002']['user_id']
        self.admin=users['admin']['user_id']
        self.backup=[set(s) for s in (friend_pairs,friend_requests,user_blocks)]
        for s in (friend_pairs,friend_requests,user_blocks): s.clear()

    def tearDown(self):
        for s,old in zip((friend_pairs,friend_requests,user_blocks),self.backup):
            s.clear(); s.update(old)

    def test_requests(self):
        a,b=self.a,self.b
        self.assertEqual([p['user_id'] for p in friend_view(a,'user002')['search']],[b])
        self.assertNotIn(a,[p['user_id'] for p in friend_view(a)['search']])
        friend_action(a,'send',b)
        self.assertIn(b,friend_view(a)['sent_ids']); self.assertIn(a,friend_view(b)['received_ids'])
        with self.assertRaises(ValueError): friend_action(a,'send',b)
        with self.assertRaises(ValueError): friend_action(b,'send',a)
        with self.assertRaises(ValueError): friend_action(a,'accept',b)
        friend_action(a,'cancel',b); self.assertFalse(friend_view(b)['received'])
        friend_action(a,'send',b); friend_action(b,'reject',a); self.assertFalse(friend_view(a)['sent'])
        friend_action(a,'send',b); friend_action(b,'accept',a)
        self.assertIn(b,friend_view(a)['friend_ids']); self.assertIn(a,friend_view(b)['friend_ids'])
        friend_action(b,'remove',a); self.assertFalse(friend_view(a)['friends'])

    def test_block_and_permissions(self):
        a,b=self.a,self.b
        friend_action(a,'send',b); friend_action(a,'block',b)
        self.assertFalse(friend_view(b)['received']); self.assertFalse(friend_view(a,'user002')['search'])
        self.assertFalse(friend_view(b,'user001')['search']); self.assertIn(b,blocked_chat_ids(a))
        with self.assertRaises(ValueError): friend_action(b,'send',a)
        with self.assertRaises(ValueError): friend_action(b,'unblock',a)
        friend_action(a,'unblock',b); self.assertTrue(friend_view(a,'user002')['search'])
        friend_action(a,'send',b); friend_action(b,'accept',a); friend_action(b,'block',a)
        self.assertFalse(friend_view(a)['friends']); friend_action(b,'unblock',a)
        self.assertFalse(friend_view(a)['friends'])
        with self.assertRaises(PermissionError): friend_view(self.admin)
        with self.assertRaises(ValueError): friend_action(a,'send',a)

    def test_recommendations(self):
        room=next(r for r in ROOMS if len(r['member_ids'])>1)
        a,b=room['member_ids'][:2]
        self.assertIn(b,[p['user_id'] for p in friend_view(a)['recommended']])
        friend_action(a,'block',b)
        self.assertNotIn(b,[p['user_id'] for p in friend_view(a)['recommended']])
        friend_action(a,'unblock',b); friend_action(a,'send',b)
        self.assertNotIn(b,[p['user_id'] for p in friend_view(a)['recommended']])

if __name__=='__main__': unittest.main(verbosity=2)
