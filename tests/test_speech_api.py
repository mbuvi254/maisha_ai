import unittest
from unittest.mock import patch
import run
from app import create_app
from app.services.speech_service import SpeechUnavailable


class SpeechApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'test'})
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session['csrf_token'] = 'test-token'
        self.headers = {'X-CSRF-Token': 'test-token'}

    def post(self, data):
        return self.client.post('/api/speech', json=data, headers=self.headers)

    def test_csrf_and_validation(self):
        self.assertEqual(self.client.post('/api/speech', json={}).status_code, 403)
        for data in ([], {}, {'text': 'Hi', 'voice': 'unknown'}, {'text': 'x' * 3001, 'voice': 'sw-KE-ZuriNeural'}, {'text': 'Hi', 'voice': 'sw-KE-ZuriNeural', 'rate': True}):
            self.assertEqual(self.post(data).status_code, 400)

    def test_mp3_response_and_no_cache(self):
        with patch('app.services.speech_service.synthesize', return_value=b'ID3test') as speech:
            response = self.post({'text': ' Habari ', 'voice': 'sw-KE-ZuriNeural'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'audio/mpeg')
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        speech.assert_called_once_with('Habari', 'sw-KE-ZuriNeural', 0, 0)

    def test_provider_unavailable(self):
        with patch('app.services.speech_service.synthesize', side_effect=SpeechUnavailable('Try again')):
            response = self.post({'text': 'Hello', 'voice': 'en-KE-AsiliaNeural'})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()['error'], 'Try again')
