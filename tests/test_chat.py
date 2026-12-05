"""Run with: .venv/bin/python -m unittest discover -s tests -v"""
import unittest
from unittest.mock import patch

import run
from app import create_app
from app.services.openrouter_service import ProviderError


class ChatFlowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'})
        self.client = self.app.test_client()
        self.service_patch = patch('app.routes.chat_routes.get_service')
        self.service = self.service_patch.start().return_value
        self.addCleanup(self.service_patch.stop)
        self.service.get_user_chats.return_value = []
        self.client.get('/')
        with self.client.session_transaction() as session:
            self.token = session['csrf_token']
        self.headers = {'X-CSRF-Token': self.token}

    def post(self, data):
        return self.client.post('/api/messages', json=data, headers=self.headers)

    def test_rejects_missing_csrf_and_invalid_messages(self):
        self.assertEqual(self.client.post('/api/messages', json={'message': 'Hi'}).status_code, 403)
        for value in ('', ' ', None, 3, 'a' * 32001):
            self.assertEqual(self.post({'message': value}).status_code, 400)
        self.assertEqual(self.client.post('/api/messages', json=[], headers=self.headers).status_code, 400)

    def test_failed_completion_does_not_create_chat_or_store_history(self):
        with patch('app.routes.chat_routes.OpenRouterService.complete', side_effect=ProviderError('Timed out')):
            self.assertEqual(self.post({'message': 'Hello', 'chat_id': None}).status_code, 502)
        self.service.save_turn.assert_not_called()
        with self.client.session_transaction() as session:
            self.assertNotIn('messages', session)
            self.assertNotIn('current_chat_id', session)

    def test_saves_complete_turn_and_keeps_cookie_small(self):
        self.service.save_turn.return_value = 'chat-1'
        self.service.load_chat_to_session.return_value = {'messages': [{'role': 'assistant', 'content': 'x' * 10000}]}
        with patch('app.routes.chat_routes.OpenRouterService.complete', return_value={'choices': [{'message': {'content': 'x' * 10000}}]}):
            response = self.post({'message': 'Hi', 'chat_id': None})
        self.assertEqual(response.status_code, 200)
        self.assertLess(len(response.headers.get('Set-Cookie', '')), 1500)
        with self.client.session_transaction() as session:
            self.assertEqual(session['current_chat_id'], 'chat-1')
            self.assertNotIn('messages', session)

    def test_rejects_stale_tab_before_provider_call(self):
        with patch('app.routes.chat_routes.OpenRouterService.complete') as provider:
            self.assertEqual(self.post({'message': 'Hi', 'chat_id': 'other'}).status_code, 409)
            provider.assert_not_called()

    def test_followup_preserves_reasoning_details(self):
        details = [{'type': 'reasoning.text', 'text': 'opaque', 'signature': 'original'}]
        history = [{'role': 'assistant', 'content': 'Hello', 'reasoning_details': details}]
        with self.client.session_transaction() as session:
            session['current_chat_id'] = 'chat-1'
        self.service.get_chat_messages_for_api.return_value = history
        self.service.save_turn.return_value = 'chat-1'
        self.service.load_chat_to_session.return_value = {'messages': []}
        with patch('app.routes.chat_routes.require_chat_owner'), patch('app.routes.chat_routes.OpenRouterService.complete', return_value={'choices': [{'message': {'content': 'Yes'}}]}) as provider:
            self.assertEqual(self.post({'message': 'Continue', 'chat_id': 'chat-1'}).status_code, 200)
            self.assertEqual(provider.call_args.args[0][0]['reasoning_details'], details)

    def test_session_survives_app_restart(self):
        cookie = self.client.get_cookie('session')
        second_app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only'})
        second_client = second_app.test_client()
        second_client.set_cookie('session', cookie.value)
        with self.client.session_transaction() as first, second_client.session_transaction() as second:
            self.assertEqual(first['user_id'], second['user_id'])


if __name__ == '__main__':
    unittest.main()
