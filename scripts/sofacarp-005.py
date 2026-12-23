"""Gill: pure operators, no authority or external effects."""
import hashlib
import re

def identity(payload, expected_sha256):
    if type(payload) is not bytes or len(payload) > 1048576:
        raise ValueError("bounded bytes required")
    if type(expected_sha256) is not str or not re.fullmatch("[0-9a-f]{64}", expected_sha256):
        raise ValueError("invalid expected digest")
    return hashlib.sha256(payload).hexdigest() == expected_sha256

def count(observations):
    if type(observations) is not list or not 1 <= len(observations) <= 4096 or any(type(x) is not bool for x in observations):
        raise ValueError("bounded nonempty boolean list required")
    return sum(observations), len(observations)

def threshold(hits, total, numerator, denominator):
    if any(type(x) is not int for x in (hits,total,numerator,denominator)):
        raise ValueError("integer ratio required")
    if not (0 <= hits <= total <= 4096 and total > 0 and 0 <= numerator <= denominator <= 1000000 and denominator > 0):
        raise ValueError("invalid ratio")
    return hits * denominator >= total * numerator

def evaluate(payload, expected_sha256, observations, numerator, denominator):
    matched = identity(payload, expected_sha256)
    hits,total = count(observations)
    passed = threshold(hits,total,numerator,denominator)
    return {"identity_matches":matched,"hits":hits,"total":total,
            "criterion":[numerator,denominator],"threshold_passes":passed,
            "status":"CANDIDATE" if matched and passed else "HOLD",
            "evidence":"CALLER_SUPPLIED","authority":"NONE","adoption":"NONE"}

if __name__ == "__main__":
    import unittest
    class Gill(unittest.TestCase):
        def test_identity(self):
            p=b"current"
            h=hashlib.sha256(p).hexdigest()
            self.assertTrue(identity(p,h))
            self.assertFalse(identity(b"stale",h))
        def test_count_threshold(self):
            self.assertEqual(count([True,False,True]),(2,3))
            self.assertTrue(threshold(2,3,2,3))
            self.assertFalse(threshold(2,3,7,10))
        def test_refusal(self):
            for x in ([],[1],[True]*4097):
                with self.assertRaises(ValueError): count(x)
            for args in ((0,0,1,2),(2,1,1,2),(1,2,1,0),(True,2,1,2)):
                with self.assertRaises(ValueError): threshold(*args)
        def test_combination(self):
            p=b"current"; h=hashlib.sha256(p).hexdigest()
            self.assertEqual(evaluate(p,h,[True,False],1,2)["status"],"CANDIDATE")
            self.assertEqual(evaluate(b"stale",h,[True],1,2)["status"],"HOLD")
            self.assertEqual(evaluate(p,h,[False],1,2)["status"],"HOLD")
    unittest.main()
