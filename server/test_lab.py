"""Offline checks for gateway validation and launch contracts."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import gateway
import lab


class TestLab(unittest.TestCase):
    def setUp(self):
        self.cfg = lab.read_config(Path(__file__).with_name("config.example.json"))

    def test_gateway_command(self):
        cmd = lab.start_command(self.cfg, "llama-server", 9999, "private.key")
        for flag, value in {"-c": "16384", "--host": "127.0.0.1", "-dev": "CUDA0,RPC0",
                            "-ts": "71/27", "--rpc": "169.254.77.253:50052"}.items():
            self.assertEqual(cmd[cmd.index(flag) + 1], value)

    @patch("lab.subprocess.check_output")
    def test_route(self, call):
        direct = {"dev": "eth1", "prefsrc": self.cfg["pc_ethernet"]}
        call.return_value = json.dumps([direct])
        self.assertEqual(lab.route(self.cfg, "gateway"), "eth1")
        call.return_value = json.dumps([dict(direct, gateway="192.168.1.1")])
        with self.assertRaises(RuntimeError):
            lab.route(self.cfg, "gateway")
        call.return_value = json.dumps([direct])
        with self.assertRaises(RuntimeError):
            lab.route(self.cfg, "worker")

    def test_placement(self):
        e = lab.Evidence()
        e.observe("llama_context: n_ctx = 16384")
        for i in range(48):
            device = "CUDA0" if i < 36 else "RPC0"
            e.observe(f"layer {i} assigned to device {device}")
        self.assertFalse(e.valid(16384))
        for name in ("output", "output_norm"):
            e.observe(f"tensor {name}.weight (10 MiB) buffer type overridden to CUDA0")
        self.assertTrue(e.valid(16384))
        self.assertFalse(e.valid(512))
        e.observe("layer 35 assigned to device RPC0")
        self.assertFalse(e.valid(16384))

    def test_conversation(self):
        messages = [{"role": role, "content": "Hello"} for role in ("user", "assistant", "user")]
        self.assertEqual(gateway.parse_messages(json.dumps({"messages": messages})), messages)
        for invalid in ([], messages[:-1], [{"role": "system", "content": "Hello"}],
                        [{"role": "user", "content": "X"*65537}]):
            with self.assertRaises(ValueError):
                gateway.parse_messages(json.dumps({"messages": invalid}))


if __name__ == "__main__":
    unittest.main()
