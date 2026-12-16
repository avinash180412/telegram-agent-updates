import tempfile, unittest, time
from pathlib import Path
from unittest.mock import patch, MagicMock
from xml.etree import ElementTree
import phone


class Calls(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = patch.object(phone, "HOME", Path(tmp.name))
        home.start()
        self.addCleanup(home.stop)
        self.c = dict(
            token="dummy",
            url="https://example.org",
            lang="en-US",
            name="Sky",
            salt="salt",
            hash=phone.digest("123456", "salt"),
            source="source",
            target="target",
        )
        self.client = phone.listener(self.c).test_client()
        with phone.db() as con:
            con.execute(
                "INSERT INTO calls VALUES('abc',?,'approval','Build & test?','sid','start','')",
                (int(time.time()),),
            )

    def post(self, step, **data):
        path = "/voice/abc/" + step
        data.setdefault("CallSid", "sid")
        sig = phone.RequestValidator("dummy").compute_signature(
            self.c["url"] + path, data
        )
        return self.client.post(path, data=data, headers={"X-Twilio-Signature": sig})

    def state(self):
        with phone.db() as con:
            return con.execute(
                "SELECT state,answer FROM calls WHERE id='abc'"
            ).fetchone()

    def unlock(self):
        r = self.post("start")
        self.assertIn(b"Sky", r.data)
        self.assertNotIn(b"Build", r.data)
        r = self.post("pin", Digits="123456")
        ElementTree.fromstring(r.data)
        self.assertIn(b"Build &amp; test?", r.data)

    def test_approve(self):
        self.unlock()
        self.post("reply", Digits="1")
        self.assertEqual(self.post("reply", Digits="2").status_code, 409)
        self.assertEqual(self.state()[0], "approved")

    def test_decline(self):
        self.unlock()
        self.post("reply", Digits="2")
        self.assertEqual(self.state()[0], "declined")

    def test_silence(self):
        self.unlock()
        self.post("reply")
        self.assertEqual(self.state()[0], "unconfirmed")

    def test_invalid(self):
        self.assertEqual(self.client.post("/voice/abc/start").status_code, 403)
        self.assertEqual(self.post("start", CallSid="other").status_code, 403)
        self.post("start")
        self.post("pin", Digits="000000")
        self.assertEqual(self.state()[0], "unconfirmed")

    def test_feedback(self):
        with phone.db() as con:
            con.execute("UPDATE calls SET event='review'")
        self.unlock()
        self.post("reply", SpeechResult="Use staging")
        self.assertEqual(tuple(self.state()), ("feedback", "Use staging"))

    def test_expired(self):
        with phone.db() as con:
            con.execute("UPDATE calls SET started=0")
        self.assertEqual(self.post("start").status_code, 403)

    def test_completed(self):
        with phone.db() as con:
            con.execute("UPDATE calls SET event='completed'")
        self.unlock()
        self.assertEqual(self.state()[0], "delivered")

    def test_busy(self):
        client = MagicMock()
        client.calls.create.return_value.sid = "test"
        client.calls.return_value.fetch.return_value.status = "busy"
        self.assertEqual(phone.attempt(self.c, client, "input", "Hello"), ("busy", ""))

    def test_readiness(self):
        self.c["probe"] = "sample"
        with patch("phone.requests.get") as get:

            def fetch(url, **kwargs):
                response = self.client.get(url)
                return MagicMock(
                    status_code=response.status_code, content=response.data
                )

            get.side_effect = fetch
            phone.check(self.c)
            with self.assertRaises(ValueError):
                phone.check(dict(self.c, probe="stale"))
