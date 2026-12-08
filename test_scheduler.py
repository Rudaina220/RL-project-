import unittest
from scheduler import overlap,student_issues,run,make_instance
class Tests(unittest.TestCase):
    def test_overlap(self):
        self.assertTrue(overlap((0,'08:00','10:00'),(0,'09:00','11:00')))
        self.assertFalse(overlap((0,'08:00','09:00'),(0,'09:00','10:00')))
    def test_student_conflicts(self):
        self.assertEqual(student_issues({'S':[(0,'08:00','10:00'),(0,'09:00','11:00'),(0,'12:00','13:00')]}),(1,1))
    def test_normal(self):
        m=run(make_instance([2],42,0),'greedy').metrics()
        for k in ['ta_conflicts','overcrowding','room_conflicts','unavailable_staff','supervision_shortfall']: self.assertEqual(m[k],0)
        self.assertEqual(m['completion'],100)
    def test_impossible(self):
        data=make_instance([2],42); data['staff']=['P01']; data['unavailable']={'P01':[(2,'00:00','23:59')]}
        m=run(data,'greedy').metrics(); self.assertGreater(m['supervision_shortfall'],0); self.assertEqual(m['unavailable_staff'],0)
    def test_capacity(self):
        data=make_instance([2],42); data['capacities']={r:1 for r in data['capacities']}; m=run(data,'greedy').metrics(); self.assertLess(m['completion'],100); self.assertEqual(m['overcrowding'],0)
if __name__=='__main__': unittest.main()
