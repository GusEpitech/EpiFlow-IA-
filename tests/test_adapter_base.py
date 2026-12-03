import unittest

from adapters.base import Adapter


def adapter_with(tiers):
    class A(Adapter):
        tier_models = tiers

    return A()


class EffectiveTiersTest(unittest.TestCase):
    def test_all_distinct(self):
        a = adapter_with({"rapide": "a", "équilibré": "b", "puissant": "c"})
        self.assertEqual(a.effective_tiers(), ["puissant", "équilibré", "rapide"])

    def test_all_none_merge_under_highest_priority(self):
        a = adapter_with({"rapide": None, "équilibré": None, "puissant": None})
        self.assertEqual(a.effective_tiers(), ["puissant"])

    def test_mixed_none_is_one_more_value(self):
        a = adapter_with({"puissant": "c", "équilibré": None, "rapide": None})
        self.assertEqual(a.effective_tiers(), ["puissant", "équilibré"])


if __name__ == "__main__":
    unittest.main()
