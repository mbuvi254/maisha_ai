import os
import unittest
from unittest.mock import patch

import run
from app.services.openrouter_service import OpenRouterService, ProviderError


class FreeChatModelTests(unittest.TestCase):
    @patch('app.services.openrouter_service.requests.post')
    def test_default_and_explicit_free_models(self, post):
        post.return_value.ok = True
        post.return_value.json.return_value = {'choices': [{'message': {'content': 'Hello'}}]}
        with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'test-key', 'OPENROUTER_MODEL': ''}):
            for model in (None, 'example/chat:free'):
                OpenRouterService().complete([{'role': 'user', 'content': 'Hi'}], model=model)
                self.assertEqual(post.call_args.kwargs['json']['model'], model or 'openrouter/free')

    @patch('app.services.openrouter_service.requests.post')
    def test_paid_models_are_rejected_before_request(self, post):
        with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'test-key', 'OPENROUTER_MODEL': 'paid/chat'}):
            for model in (None, 'another/paid-chat'):
                with self.assertRaisesRegex(ProviderError, 'Only free'):
                    OpenRouterService().complete([], model=model)
        post.assert_not_called()
