import os
import unittest
from unittest.mock import MagicMock, patch

import requests
import run
from app import create_app


class TranslationTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app({'TESTING': True, 'SECRET_KEY': 'test'}).test_client()
        with self.client.session_transaction() as session:
            session['csrf_token'] = 'test'
        self.headers = {'X-CSRF-Token': 'test'}
        model_patch = patch('app.routes.chat_routes.TranslationModel')
        self.model = model_patch.start().return_value
        self.addCleanup(model_patch.stop)
        self.model.save.return_value = 'saved-translation'
        self.env = patch.dict(os.environ, {'GOOGLE_TRANSLATE_API_KEY': 'test-google-key', 'TRANSLATION_PROVIDER': 'google'})
        self.env.start()
        self.addCleanup(self.env.stop)

    def translate(self, text='Hello'):
        return self.client.post('/api/translate', json={'text': text}, headers=self.headers)

    def test_validation_and_csrf(self):
        self.assertEqual(self.client.post('/api/translate', json={'text': 'Hello'}).status_code, 403)
        for data in ([], {}, {'text': None}, {'text': ' '}, {'text': 'x' * 6001}):
            self.assertEqual(self.client.post('/api/translate', json=data, headers=self.headers).status_code, 400)

    def test_google_request_and_conversation_unchanged(self):
        with self.client.session_transaction() as session:
            session['current_chat_id'] = 'existing-chat'
        with patch('app.services.translation_service.requests.post') as post:
            post.return_value.status_code = 200
            post.return_value.ok = True
            post.return_value.json.return_value = {'data': {'translations': [{'translatedText': 'Habari &amp; karibu'}]}}
            response = self.translate()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['text'], 'Habari & karibu')
        self.assertEqual(response.get_json()['provider'], 'google')
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs['json'], {'q': 'Hello', 'source': 'en', 'target': 'sw', 'format': 'text', 'model': 'nmt'})
        self.assertEqual(kwargs['headers']['x-goog-api-key'], 'test-google-key')
        self.assertNotIn('test-google-key', response.get_data(as_text=True))
        with self.client.session_transaction() as session:
            self.assertEqual(session['current_chat_id'], 'existing-chat')

    def test_missing_key_does_not_call_google(self):
        with patch.dict(os.environ, {'GOOGLE_TRANSLATE_API_KEY': ''}), patch('app.services.translation_service.requests.post') as post:
            response = self.translate()
        self.assertEqual(response.status_code, 503)
        self.assertIn('GOOGLE_TRANSLATE_API_KEY', response.get_json()['error'])
        post.assert_not_called()

    def test_http_errors(self):
        for upstream, expected in ((401, 503), (403, 503), (429, 429), (500, 502)):
            with self.subTest(upstream=upstream), patch('app.services.translation_service.requests.post') as post:
                post.return_value.status_code = upstream
                post.return_value.ok = False
                self.assertEqual(self.translate().status_code, expected)

    def test_connection_and_timeout(self):
        for error, expected in ((requests.Timeout(), 504), (requests.ConnectionError(), 502)):
            with self.subTest(error=type(error).__name__), patch('app.services.translation_service.requests.post', side_effect=error):
                self.assertEqual(self.translate().status_code, expected)

    def test_malformed_and_empty_results(self):
        for result in (None, {}, {'data': {'translations': []}}, {'data': {'translations': [{'translatedText': ''}]}}):
            with self.subTest(result=result), patch('app.services.translation_service.requests.post') as post:
                post.return_value.status_code = 200
                post.return_value.ok = True
                post.return_value.json.return_value = result
                self.assertEqual(self.translate().status_code, 502)


class FreeTranslationTests(unittest.TestCase):
    setUp = TranslationTests.setUp
    translate = TranslationTests.translate

    def test_free_model_without_google_key(self):
        with patch.dict(os.environ, {'TRANSLATION_PROVIDER': 'openrouter', 'GOOGLE_TRANSLATE_API_KEY': '', 'TRANSLATION_MODEL': '~recursive/flint-latest:free'}), patch('app.services.openrouter_service.OpenRouterService.complete') as complete:
            complete.return_value = {'choices': [{'message': {'content': 'Habari yako?'}}]}
            response = self.translate('How are you?')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['provider'], 'openrouter')
        self.assertEqual(response.get_json()['text'], 'Habari yako?')
        self.assertEqual(complete.call_args.kwargs['model'], '~recursive/flint-latest:free')
        self.assertFalse(complete.call_args.kwargs['reasoning'])

    def test_rejects_paid_model(self):
        with patch.dict(os.environ, {'TRANSLATION_PROVIDER': 'openrouter', 'TRANSLATION_MODEL': 'paid/model'}), patch('app.services.openrouter_service.OpenRouterService.complete') as complete:
            self.assertEqual(self.translate().status_code, 503)
        complete.assert_not_called()


class TranslationHistoryTests(unittest.TestCase):
    setUp = TranslationTests.setUp
    translate = TranslationTests.translate

    def test_successful_translation_is_saved(self):
        with patch('app.services.translation_service.TranslationService.translate', return_value='Habari'):
            response = self.translate()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()['saved'])
        self.assertEqual(response.get_json()['id'], 'saved-translation')
        with self.client.session_transaction() as session:
            self.model.save.assert_called_once_with(session['user_id'], 'Hello', 'Habari', 'google')

    def test_history_is_scoped_and_searchable(self):
        self.model.list.return_value = ([{'id': 't1'}], False)
        response = self.client.get('/api/translations?q=habari&offset=20')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['next_offset'], 21)
        with self.client.session_transaction() as session:
            self.model.list.assert_called_once_with(session['user_id'], 'habari', 20)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')

    def test_missing_or_foreign_translation_is_not_found(self):
        self.model.get.return_value = None
        self.assertEqual(self.client.get('/api/translations/foreign-id').status_code, 404)
        with self.client.session_transaction() as session:
            self.model.get.assert_called_once_with(session['user_id'], 'foreign-id')

    def test_invalid_history_page(self):
        for query in ('offset=-1', 'offset=x', 'offset=9999999', 'q=' + 'x' * 201):
            self.assertEqual(self.client.get('/api/translations?' + query).status_code, 400)
        self.model.list.assert_not_called()
