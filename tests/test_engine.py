import unittest
from dial.engine import Contract, State, Evaluator, Decision

class Tests(unittest.TestCase):
    def setUp(self):
        self.e = Evaluator({"read": Contract(("id",), True), "write": Contract(("id",), False, ("approved",))})
        self.s = State("alice", "v1", frozenset({"read", "write"}), frozenset())
    def test_unknown(self):
        self.assertEqual(self.e.evaluate("other", {}, self.s)[0], Decision.UNKNOWN)
    def test_missing(self):
        self.assertEqual(self.e.evaluate("read", {}, self.s)[0], Decision.BLOCK)
    def test_prerequisite(self):
        self.assertEqual(self.e.evaluate("write", {"id":1}, self.s)[0], Decision.UNKNOWN)
    def test_reuse(self):
        self.e.observe("read", {"id":1}, self.s, {"value":2}, True)
        self.assertEqual(self.e.result("read", {"id":1}, self.s), {"value":2})
        for s in [State("bob","v1",self.s.permissions,self.s.facts), State("alice","v2",self.s.permissions,self.s.facts), State("alice",None,self.s.permissions,self.s.facts)]:
            self.assertEqual(self.e.evaluate("read", {"id":1}, s)[0], Decision.EXECUTE)
    def test_permission(self):
        s = State("alice","v1",frozenset(),frozenset())
        self.assertEqual(self.e.evaluate("read", {"id":1}, s)[0], Decision.BLOCK)
    def test_invalidate(self):
        self.e.observe("read", {"id":1}, self.s, 2, True)
        self.e.observe("write", {"id":1}, self.s, None, True)
        self.assertEqual(self.e.evaluate("read", {"id":1}, self.s)[0], Decision.EXECUTE)
