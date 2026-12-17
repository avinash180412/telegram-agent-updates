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

    def test_private_audio(self):
        with phone.db() as con:
            for part in ("intro", "task"):
                con.execute(
                    "INSERT INTO media VALUES('abc',?,?,?,?)",
                    (part, part, b"audio", int(time.time()) + 100),
                )
        self.assertIn(b"/audio/intro.mp3", self.post("start").data)
        self.assertEqual(self.client.get("/audio/task.mp3").status_code, 404)
        self.assertIn(b"/audio/task.mp3", self.post("pin", Digits="123456").data)
        self.assertEqual(self.client.get("/audio/task.mp3").data, b"audio")
        with phone.db() as con:
            con.execute("UPDATE media SET expires=0")
        self.assertEqual(self.client.get("/audio/task.mp3").status_code, 404)

    @patch("speech.requests.post")
    def test_voice(self, post):
        import requests

        c = dict(self.c, eleven="dummy", voice="sample")
        post.return_value = MagicMock(
            status_code=200, headers={"Content-Type": "audio/mpeg"}, content=b"x" * 500
        )
        self.assertEqual(set(phone.clips(c, "hello", "question")), {"intro", "task"})
        post.return_value.status_code = 429
        self.assertEqual(phone.clips(c, "hello", "question"), {})
        post.side_effect = requests.Timeout()
        self.assertEqual(phone.clips(c, "hello", "question"), {})
        post.reset_mock()
        self.assertEqual(phone.clips(self.c, "hello", "question"), {})
        post.assert_not_called()

    def test_setup_and_rename(self):
        import sys

        config = phone.HOME / "settings.json"
        with patch.object(phone, "CONFIG", config):
            with patch(
                "getpass.getpass",
                side_effect=[
                    "AC" + "f" * 32,
                    "x" * 32,
                    "+" + "1" * 11,
                    "+" + "2" * 11,
                    "123456",
                    "123456",
                    "dummy",
                ],
            ), patch(
                "builtins.input",
                side_effect=["https://example.org", "Sky", "en-IN", "y", "n", "sample"],
            ):
                phone.setup()
            settings = phone.read_config(config)
            self.assertEqual(settings["voice"], "sample")
            self.assertNotIn("pin", settings)
            with patch.object(sys, "argv", ["phone.py", "rename"]), patch(
                "builtins.input", return_value="आशा"
            ):
                phone.main()
            updated = phone.read_config(config)
            self.assertEqual(updated["name"], "आशा")
            self.assertNotEqual(updated["probe"], settings["probe"])

    def test_retry_reuses_audio(self):
        import sys

        settings = dict(self.c, retry="y", fallback="n", sid="dummy")
        with patch.object(
            sys, "argv", ["phone.py", "call", "review", "How?"]
        ), patch.object(phone, "read_config", return_value=settings), patch.object(
            phone, "check"
        ), patch.object(
            phone, "Client"
        ), patch.object(
            phone, "clips", return_value={"intro": b"mp3"}
        ) as clips, patch.object(
            phone.time, "sleep"
        ), patch.object(
            phone, "attempt", side_effect=[("busy", ""), ("feedback", "blue")]
        ) as attempt:
            phone.main()
            clips.assert_called_once()
            self.assertEqual(attempt.call_count, 2)
            self.assertEqual(attempt.call_args_list[0], attempt.call_args_list[1])

    def test_safe_errors(self):
        from twilio.base.exceptions import TwilioRestException

        error = TwilioRestException(
            400, "private-url", "secret destination", code=21219
        )
        message = phone.explain(error)
        self.assertIn("21219", message)
        self.assertNotIn("secret", message)
        self.assertNotIn("private", message)

    def test_diagnose_no_call(self):
        client = MagicMock()
        account = client.api.accounts.return_value.fetch.return_value
        account.type = "Trial"
        account.status = "active"
        client.incoming_phone_numbers.list.return_value = [
            MagicMock(capabilities={"voice": True})
        ]
        client.outgoing_caller_ids.list.return_value = []
        report = phone.provider_report(client, dict(self.c, sid="dummy"))
        self.assertFalse(report["trial_destination_listed"])
        self.assertEqual(report["source"], "voice enabled")
        client.calls.create.assert_not_called()

    @patch("speech.requests.post")
    def test_speech_error(self, post):
        post.return_value.status_code = 401
        info = {}
        self.assertFalse(
            phone.clips(
                dict(self.c, eleven="dummy", voice="sample"), "hello", "question", info
            )
        )
        self.assertIn("401", info["elevenlabs"])

    def test_string_code(self):
        from twilio.base.exceptions import TwilioRestException

        self.assertIn(
            "21219",
            phone.explain(TwilioRestException(400, "private", "secret", code="21219")),
        )

    def test_provider_tests(self):
        import sys

        with patch.object(
            phone, "read_config", return_value=dict(self.c, sid="dummy", eleven="test")
        ), patch.object(phone, "Client") as client, patch.object(
            phone, "synthesize"
        ) as synth:
            with patch.object(sys, "argv", ["phone.py", "test-voice"]):
                phone.main()
                client.assert_not_called()
            with patch.object(sys, "argv", ["phone.py", "test-trial"]):
                phone.main()
                synth.assert_called_once()
                client.return_value.calls.create.assert_called_once_with(
                    to=self.c["target"],
                    from_=self.c["source"],
                    url="https://webhooks.twilio.com/v1/Voice/Template/voice_speech_recognition",
                )

    def test_voice_reason(self):
        response = MagicMock(status_code=401)
        response.json.return_value = {
            "detail": {"status": "invalid_api_key", "message": "secret"}
        }
        self.assertIn("invalid_api_key", phone.voice_error(response))
        self.assertNotIn("secret", phone.voice_error(response))

    def test_update_token(self):
        import sys

        with patch.object(sys, "argv", ["phone.py", "update-token"]), patch.object(
            phone, "read_config", return_value=self.c.copy()
        ), patch.object(phone.getpass, "getpass", return_value="z" * 32), patch.object(
            phone, "save"
        ) as save:
            phone.main()
            save.assert_called_once_with(dict(self.c, token="z" * 32))

    def test_callback_minimal(self):
        import sys

        with patch.object(sys, "argv", ["phone.py", "test-callback"]), patch.object(
            phone, "read_config", return_value=dict(self.c, sid="dummy", eleven="dummy")
        ), patch.object(phone, "check"), patch.object(
            phone, "Client"
        ) as constructor, patch(
            "speech.requests.post"
        ) as post, patch.object(
            phone, "run"
        ) as fallback:
            calls = constructor.return_value.calls
            calls.create.return_value.sid = "test"
            calls.return_value.fetch.return_value.status = "busy"
            with self.assertRaises(SystemExit):
                phone.main()
            calls.create.assert_called_once()
            self.assertEqual(set(calls.create.call_args.kwargs), {"to", "from_", "url"})
            post.assert_not_called()
            fallback.assert_not_called()

    def test_probe(self):
        def post(url, **kwargs):
            response = self.client.post(
                url, data=kwargs["data"], headers=kwargs["headers"]
            )
            return MagicMock(status_code=response.status_code, content=response.data)

        with patch("phone.requests.post", side_effect=post):
            phone.probe(self.c)
        self.assertEqual(self.client.post("/voice/abc/probe").status_code, 403)
        self.assertEqual(self.state()[0], "start")

    def test_signed_start_query(self):
        path = "/voice/abc/start?CallSid=sid"
        sig = phone.RequestValidator("dummy").compute_signature(
            self.c["url"] + path, {}
        )
        headers = {"X-Twilio-Signature": sig}
        self.assertEqual(
            self.client.get(path + "&x=y", headers=headers).status_code, 403
        )
        self.assertEqual(self.client.get(path, headers=headers).status_code, 200)

    def link(self, event="review"):
        with phone.db() as con:
            con.execute("UPDATE calls SET event=?", (event,))
            return phone.trial_url(con, self.c, "abc", "start", int(time.time()))

    def test_trial_links(self):
        url = self.link()

        def next_step(result):
            self.assertEqual(result.status_code, 200)
            return ElementTree.fromstring(result.data).find("Gather").attrib["action"]

        self.assertEqual(self.client.post(url + "x").status_code, 403)
        self.assertEqual(
            self.client.post(url, data={"CallSid": "other"}).status_code, 403
        )
        self.assertEqual(
            self.client.post(url, headers={"X-Twilio-Signature": "wrong"}).status_code,
            403,
        )
        pin = next_step(self.client.post(url))
        self.assertEqual(self.client.post(url).status_code, 403)
        reply = next_step(self.client.post(pin, data={"Digits": "123456"}))
        self.assertEqual(self.client.post(pin).status_code, 403)
        self.client.post(reply, data={"SpeechResult": "blue"})
        self.assertEqual(tuple(self.state()), ("feedback", "blue"))
        self.assertEqual(self.client.post(reply).status_code, 403)

    def test_link_cannot_approve(self):
        self.assertEqual(self.client.post(self.link("approval")).status_code, 403)

    def test_link_wrong_pin(self):
        pin = (
            ElementTree.fromstring(self.client.post(self.link()).data)
            .find("Gather")
            .attrib["action"]
        )
        self.client.post(pin, data={"Digits": "000000"})
        self.assertEqual(self.state()[0], "unconfirmed")
        self.assertEqual(
            self.client.post(pin, data={"Digits": "123456"}).status_code, 403
        )

    def test_audio_preflight_and_range(self):
        with phone.db() as con:
            con.execute(
                "INSERT INTO media VALUES('abc','intro','demo',?,?)",
                (b"sound", int(time.time()) + 90),
            )

        def get(url, **kwargs):
            response = self.client.get(url, headers=kwargs["headers"])
            return MagicMock(
                content=response.data,
                status_code=response.status_code,
                headers=response.headers,
            )

        with patch("phone.requests.get", side_effect=get):
            self.assertTrue(phone.audio_ready(self.c, "abc", b"sound"))
            self.assertFalse(phone.audio_ready(self.c, "abc", b"wrong"))
        response = self.client.get("/audio/demo.mp3", headers={"Range": "bytes=0-2"})
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response.data, b"sou")

    def test_audio_failure_falls_back(self):
        client = MagicMock()
        client.calls.create.return_value.sid = "test"
        client.calls.return_value.fetch.return_value.status = "busy"
        audio = {"intro": b"sample", "task": b"private"}
        with patch.object(phone, "audio_ready", return_value=False):
            phone.attempt(self.c, client, "review", "hello", audio)
        self.assertEqual(audio, {})
        with phone.db() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM media").fetchone()[0], 0)
        client.calls.create.assert_called_once()
