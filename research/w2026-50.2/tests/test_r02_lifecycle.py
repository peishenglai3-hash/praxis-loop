import unittest
from r02_lifecycle import fictional,scoped,run
from provenance import make

class Lifecycle(unittest.TestCase):
    def test_original_immutable_adoption_and_corroboration_are_separate(self):
        self.assertFalse(fictional([{'kind':'adopt'}])['month_corroborated'])
        r=fictional([{'kind':'independent_month_measurement','month':5}])
        self.assertTrue(r['month_corroborated']);self.assertFalse(r['original_literal_May'])
        self.assertFalse(fictional([{'kind':'reject_adoption'}])['event_proven_false'])
        with self.assertRaises(ValueError):fictional([{'kind':'overwrite_original'}])
    def test_station_scope_retraction_and_revisit(self):
        a=dict(make('a',0),scope='a');b=dict(make('b',1),scope='b')
        r=scoped([a,b]);self.assertFalse(r['a']['unresolved']);self.assertFalse(r['b']['unresolved'])
        other=dict(make('a2',1),scope='a')
        self.assertTrue(scoped([a,b,other])['a']['unresolved'])
        withdrawn=dict(make('w',0,3,kind='retract'),scope='a',target_root='a2')
        self.assertEqual(scoped([a,b,other,withdrawn])['a']['roots'],['a'])
        self.assertEqual(scoped([a,b,other,withdrawn])['b'],r['b'])

if __name__=='__main__':unittest.main()
