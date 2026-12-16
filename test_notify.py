import os
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import notify


class Notifications(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        config = patch.object(notify, "CONFIG", Path(temp.name) / "private/config.json")
        config.start()
        self.addCleanup(config.stop)
        self.token = "11:" + "x" * 32
        with patch("getpass.getpass", side_effect=[self.token, "-12345"]):
            notify.setup()

    def test_private(self):
        if os.name == "nt":
            self.assertTrue(notify.CONFIG.read_bytes().startswith(b"DPAPI1:"))
            self.assertNotIn(self.token.encode(), notify.CONFIG.read_bytes())
            return
        self.assertEqual(notify.CONFIG.stat().st_mode & 0o777, 0o600)

    @patch("http.client.HTTPSConnection")
    def test_events(self, connection):
        client = connection.return_value
        response = client.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"ok":true}'
        for event in notify.EVENTS:
            notify.send(event, "Build", self.token)
            data = json.loads(client.request.call_args.args[2])
            self.assertEqual(data["chat_id"], "-12345")
            self.assertTrue(data["text"].startswith(event.upper()))
            self.assertIn("+00:00", data["text"])
            self.assertNotIn(self.token, data["text"])

    @patch("http.client.HTTPSConnection")
    def test_failure(self, connection):
        connection.return_value.getresponse.return_value.status = 403
        with self.assertRaisesRegex(SystemExit, "403"):
            notify.send("problem", "Build", "Access denied")
