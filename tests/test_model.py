import json
import os
import unittest
from unittest.mock import patch

from agentlab.model import Chat


class ModelTests(unittest.TestCase):
    def test_remote_transport(self):
        with self.assertRaises(ValueError):
            Chat("test", "http://example.com")
        with self.assertRaises(ValueError):
            Chat("test", input_rate=-1)
        with self.assertRaises(ValueError):
            Chat("test", output_rate=float("nan"))

    @patch.dict(os.environ, AGENTLAB_API_KEY="fixture")
    @patch("urllib.request.urlopen")
    def test_protocol(self, send):
        response = send.return_value.__enter__.return_value
        result = {
            "choices": [{"message": {"content": "{}"}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 8},
        }
        response.read.return_value = json.dumps(result)
        adapter = Chat("test", "https://example.org/v1", 1, 2)
        self.assertEqual(adapter([], 100, 3), ("{}", 12, 8))
        request = send.call_args.args[0]
        self.assertEqual(request.full_url, "https://example.org/v1/chat/completions")
        self.assertEqual(request.unredirected_hdrs["Authorization"], "Bearer fixture")
        self.assertEqual(json.loads(request.data)["max_tokens"], 100)
        self.assertAlmostEqual(adapter.price(12, 8), 0.000028)
        result["usage"]["prompt_tokens"] = -5
        response.read.return_value = json.dumps(result)
        with self.assertRaises(ValueError):
            adapter([], 100, 3)
