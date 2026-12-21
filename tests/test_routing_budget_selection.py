import unittest
from worker.routing_budget_selection import (
    GIB,NORTHEAST_MD5,PACIFIC_MD5,SMALL_ENVELOPE_BYTES,
    STANDARD_ENVELOPE_BYTES,select_profile,
)


class BudgetSelectionTests(unittest.TestCase):
    def northeast(self,available=8*GIB,ancestors=(),**kw):
        return select_profile("us-northeast",STANDARD_ENVELOPE_BYTES,NORTHEAST_MD5,available,ancestors,**kw)

    def test_measured_profile(self):
        self.assertEqual(self.northeast()["budget_bytes"],4*GIB)
        self.assertEqual(self.northeast(6*GIB)["state"],"ready")
        self.assertEqual(self.northeast()["evidence"],"verified")
        self.assertEqual(self.northeast(6*GIB-1)["state"],"insufficient-headroom")
        self.assertEqual(self.northeast(16*GIB,[5*GIB])["state"],"insufficient-headroom")

    def test_ready_graph_does_not_require_new_budget(self):
        self.assertEqual(self.northeast(None,None,already_ready=True),
                         {"state":"retain","budget_bytes":None})

    def test_unknown_source_or_capacity(self):
        self.assertEqual(self.northeast(None)["state"],"capacity-unknown")
        self.assertEqual(self.northeast(8*GIB,None)["state"],"capacity-unknown")
        self.assertEqual(select_profile("imported",1,"",8*GIB,[])["state"],"unknown-source")
        self.assertEqual(select_profile("us-northeast",STANDARD_ENVELOPE_BYTES+1,NORTHEAST_MD5,8*GIB,[])["state"],"profile-unverified")

    def test_new_versions_use_trial_not_exact_source_requirement(self):
        updated=select_profile("us-northeast",STANDARD_ENVELOPE_BYTES,"a"*32,8*GIB,[])
        self.assertEqual((updated["state"],updated["budget_bytes"],updated["evidence"]),
                         ("trial",4*GIB,"size-envelope-trial"))
        pacific=select_profile("us-pacific",172867812,PACIFIC_MD5,8*GIB,[])
        self.assertEqual((pacific["state"],pacific["budget_bytes"]),("trial",4*GIB))

    def test_small_trial_and_no_unsafe_downshift(self):
        small=select_profile("imported",SMALL_ENVELOPE_BYTES,"a"*32,4*GIB,[])
        self.assertEqual((small["state"],small["budget_bytes"]),("trial",2*GIB))
        for available,parents in ((4*GIB-1,[]),(8*GIB,[4*GIB-1])):
            limited=select_profile("liechtenstein",3531143,"a"*32,available,parents)
            self.assertEqual(limited["state"],"insufficient-headroom")
        bigger=select_profile("imported",SMALL_ENVELOPE_BYTES+1,"a"*32,4*GIB,[])
        self.assertEqual((bigger["state"],bigger["budget_bytes"]),("insufficient-headroom",4*GIB))
        self.assertEqual(self.northeast(4*GIB)["state"],"insufficient-headroom")
        self.assertEqual(select_profile("us-pacific",172867812,PACIFIC_MD5,4*GIB,[])["state"],"insufficient-headroom")


    def test_trial_budget_does_not_require_provider_receipt(self):
        from worker.routing_budget_selection import trial_budget
        for size in (1323403,1323404,3531142,3531143):
            self.assertEqual(trial_budget(size),2*GIB)
        self.assertEqual(trial_budget(3531144),4*GIB)
        self.assertEqual(trial_budget(SMALL_ENVELOPE_BYTES+1),4*GIB)
        for invalid in (0,True,STANDARD_ENVELOPE_BYTES+1):
            with self.assertRaises(ValueError):
                trial_budget(invalid)
