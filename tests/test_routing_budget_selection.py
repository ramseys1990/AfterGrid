import unittest
from worker.routing_budget_selection import GIB,NORTHEAST_MD5,PACIFIC_MD5,select_profile


class BudgetSelectionTests(unittest.TestCase):
    def northeast(self,available=8*GIB,ancestors=(),**kw):
        return select_profile("us-northeast",1819005534,NORTHEAST_MD5,available,ancestors,**kw)

    def test_measured_profile(self):
        self.assertEqual(self.northeast()["budget_bytes"],4*GIB)
        self.assertEqual(self.northeast(6*GIB)["state"],"ready")
        self.assertEqual(self.northeast(6*GIB-1)["state"],"insufficient-headroom")
        self.assertEqual(self.northeast(16*GIB,[5*GIB])["state"],"insufficient-headroom")

    def test_ready_graph_does_not_require_new_budget(self):
        self.assertEqual(self.northeast(None,None,already_ready=True),
                         {"state":"retain","budget_bytes":None})

    def test_unknown_source_or_capacity(self):
        self.assertEqual(self.northeast(None)["state"],"capacity-unknown")
        self.assertEqual(self.northeast(8*GIB,None)["state"],"capacity-unknown")
        self.assertEqual(select_profile("us-northeast",1819005534,"a"*32,8*GIB,[])["state"],"profile-unverified")
        self.assertEqual(select_profile("us-northeast",1819005535,NORTHEAST_MD5,8*GIB,[])["state"],"profile-unverified")
        self.assertEqual(select_profile("us-pacific",172867812,PACIFIC_MD5,4*GIB,[])["state"],"profile-unverified")
        self.assertEqual(select_profile("imported",1,"",8*GIB,[])["state"],"unknown-source")

    def test_no_unvalidated_two_gib_profile(self):
        self.assertEqual(self.northeast(4*GIB)["state"],"insufficient-headroom")
        self.assertEqual(select_profile("small",100,"a"*32,4*GIB,[])["state"],"profile-unverified")
