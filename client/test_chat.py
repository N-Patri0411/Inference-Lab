"""Offline regression tests for the CLI and streaming protocol."""
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import chat


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.output = io.StringIO()
        self.errors = io.StringIO()
        for context in (redirect_stdout(self.output), redirect_stderr(self.errors)):
            context.__enter__()
            self.addCleanup(context.__exit__, None, None, None)

    def test_history_reset_and_failed_turn(self):
        commands = ["first", "failed", "follow-up", "/clear", "new", "/exit"]
        replies = ["one", ValueError("interrupted"), "two", "three"]
        with patch("builtins.input", side_effect=commands), patch.object(
            chat, "request", side_effect=replies
        ) as request:
            chat.chat(Mock(), False)
        self.assertEqual([t["content"] for t in request.call_args_list[2].args[1]],
                         ["first", "one", "follow-up"])
        self.assertEqual(request.call_args.args[1], [{"role": "user", "content": "new"}])

    def test_stream(self):
        events = [b'data: {"choices":[{"delta":{"content":"Hello "}}]}\n',
                  b'data: {"choices":[{"delta":{"content":"there"},"finish_reason":"length"}]}\n',
                  b'data: [DONE]\n']
        self.assertEqual(chat.read_stream(events, 0, True), "Hello there")
        self.assertEqual(self.output.getvalue(), "Hello there\n")
        self.assertIn("Output limit", self.errors.getvalue())
        self.assertIn("First text", self.errors.getvalue())

    def test_interrupted_stream(self):
        with self.assertRaisesRegex(ValueError, "before completion"):
            chat.read_stream([], 0, False)

    def test_pin_verified_before_sending_credentials(self):
        with patch.object(chat, "HTTPSConnection") as factory:
            conn = factory.return_value
            conn.sock.getpeercert.return_value = b"other"
            with self.assertRaisesRegex(ValueError, "Unexpected gateway"):
                chat.request(Mock(certificate=b"pinned"), [])
            conn.request.assert_not_called()
            conn.close.assert_called_once()

    def test_unauthorized(self):
        with patch.object(chat, "HTTPSConnection") as factory:
            conn = factory.return_value
            conn.sock.getpeercert.return_value = b"pinned"
            conn.getresponse.return_value.status = 401
            with self.assertRaisesRegex(ValueError, "401"):
                chat.request(Mock(certificate=b"pinned", key="demo"), [])
            self.assertEqual(conn.request.call_count, 1)

    def test_prompt_file(self):
        with patch("sys.argv", ["chat.py", "--profile", "profile.json", "--prompt-file", "q.txt"]), \
                patch.object(chat, "load_profile", return_value="profile"), \
                patch.object(Path, "read_text", return_value="hello"), \
                patch.object(chat, "request") as request:
            chat.main()
        request.assert_called_once_with("profile", [{"role": "user", "content": "hello"}], False)


if __name__ == "__main__":
    unittest.main()
