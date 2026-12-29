"""Offline checks for the opt-in Bedrock diagnostic; never call the network."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from test_bedrock import run_check, read_settings


class TestBedrockCheck(unittest.TestCase):
    def setUp(self):
        self.env = {
            "OPENAI_API_KEY": "fake-test-key",
            "OPENAI_BASE_URL": "https://example.invalid/v1",
            "BEDROCK_MODEL_ID": "fake-model",
        }
        self.output = Mock()
        self.factory = Mock()

    def test_missing_key_fails_before_client_init(self):
        self.assertEqual(run_check({}, client_factory=self.factory, output=self.output), 2)
        self.factory.assert_not_called()

    def test_default_check_never_initializes_client(self):
        self.assertEqual(run_check(self.env, client_factory=self.factory, output=self.output), 0)
        self.factory.assert_not_called()

    def test_live_uses_configured_model_and_no_retries(self):
        client = self.factory.return_value
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Example response"))]
        )
        self.assertEqual(run_check(self.env, live=True, client_factory=self.factory, output=self.output), 0)
        self.assertEqual(self.factory.call_args.kwargs["base_url"], self.env["OPENAI_BASE_URL"])
        self.assertEqual(self.factory.call_args.kwargs["max_retries"], 0)
        self.assertEqual(client.chat.completions.create.call_args.kwargs["model"], "fake-model")
        client.chat.completions.create.assert_called_once()

    def test_empty_response_is_failure(self):
        self.factory.return_value.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=" "))]
        )
        self.assertEqual(run_check(self.env, live=True, client_factory=self.factory, output=self.output), 1)

    def test_provider_error_does_not_print_secrets(self):
        self.factory.side_effect = RuntimeError("fake-test-key secret details")
        self.assertEqual(run_check(self.env, live=True, client_factory=self.factory, output=self.output), 1)
        self.assertNotIn("fake-test-key", str(self.output.call_args_list))

    def test_non_https_endpoint_rejected(self):
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            read_settings({**self.env, "OPENAI_BASE_URL": "http://example.invalid"})


if __name__ == "__main__":
    unittest.main()
