import os
import tempfile
import threading
import unittest

from runner import schema, store
from runner.tests.test_schema import good


def rec(key="a" * 64, status="ok"):
    r = good()
    r["key"] = key
    if status != "ok":
        r.update(status=status, value=None, timing=None, log_tail=[])
    return r


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def test_put_get(self):
        with store.Store(self.dir) as s:
            self.assertIsNone(s.get("a" * 64))
            self.assertTrue(s.put(rec()))
            self.assertEqual(s.get("a" * 64), rec())
            self.assertEqual(s.keys(), ["a" * 64])

    def test_failures_are_never_cached(self):
        with store.Store(self.dir) as s:
            for st in ("crash", "timeout", "oom", "stalled", "garbage", "error", "wrong_input",
                       "missing_tool", "input_unavailable"):
                self.assertFalse(s.put(rec(status=st)), st)
            self.assertEqual(s.keys(), [])
            self.assertTrue(s.put(rec(status="unsupported")))

    def test_corrupt_record_is_a_reported_miss(self):
        msgs = []
        with store.Store(self.dir, emit=msgs.append) as s:
            s.put(rec())
            path = s._path("a" * 64)
            with open(path) as fh:
                raw = fh.read()
            for mutate in (lambda t: t.replace('"n": 3', '"n": 4'), lambda t: t[:-5], lambda t: "garbage"):
                with open(path, "w") as f:
                    f.write(mutate(raw))
                self.assertIsNone(s.get("a" * 64))
            self.assertEqual(len(s.corrupt), 3)
            self.assertIn("corrupt record ignored", msgs[0])

    def test_record_under_the_wrong_key_is_a_miss(self):
        with store.Store(self.dir) as s:
            s.put(rec())
            os.makedirs(os.path.dirname(s._path("b" * 64)), exist_ok=True)
            os.replace(s._path("a" * 64), s._path("b" * 64))
            self.assertIsNone(s.get("b" * 64))
            self.assertEqual(len(s.corrupt), 1)

    def test_one_writer(self):
        s = store.Store(self.dir)
        with self.assertRaises(store.StoreLocked):
            store.Store(self.dir)
        reader = store.Store(self.dir, writer=False)
        with self.assertRaises(store.StoreLocked):
            reader.put(rec())
        s.close()
        store.Store(self.dir).close()

    def test_no_temporary_files_remain(self):
        with store.Store(self.dir) as s:
            s.put(rec())
            s.put_blob([1.0, 2.0])
        names = [f for _, _, fs in os.walk(self.dir) for f in fs]
        self.assertFalse([n for n in names if n.endswith(".tmp")])

    def test_blobs_are_content_addressed_and_verified(self):
        with store.Store(self.dir) as s:
            name = s.put_blob([1.0, float("nan"), 3.0])
            self.assertEqual(name, schema.values_digest([1.0, float("nan"), 3.0]))
            got = s.get_blob(name)
            self.assertEqual(got[0], 1.0)
            self.assertNotEqual(got[1], got[1])
            with open(os.path.join(self.dir, "blobs", name + ".json"), "w") as f:
                f.write("[9.0]")
            self.assertIsNone(s.get_blob(name))
            self.assertIsNone(s.get_blob("0" * 64))

    def test_concurrent_blob_writes(self):
        with store.Store(self.dir) as s:
            ts = [threading.Thread(target=lambda: [s.put_blob([1.0] * 100) for _ in range(20)]) for _ in range(4)]
            [t.start() for t in ts]
            [t.join() for t in ts]
            self.assertIsNotNone(s.get_blob(schema.values_digest([1.0] * 100)))


if __name__ == "__main__":
    unittest.main()
