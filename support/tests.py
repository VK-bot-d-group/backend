import json
from django.test import TestCase, Client, override_settings
from django.urls import reverse


@override_settings(VK_CONFIRMATION_CODE='conf', VK_SECRET_KEY='sec')
class VKCallbackTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.url = reverse('vk_callback')

    def post(self, payload):
        return self.client.post(
            self.url, data=json.dumps(payload), content_type='application/json'
        )

    def test_confirmation(self):
        r = self.post({'type': 'confirmation'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), 'conf')

    def test_bad_secret(self):
        r = self.post({'type': 'message_new', 'secret': 'wrong', 'event_id': '1'})
        self.assertEqual(r.status_code, 403)

    def test_message_new(self):
        payload = {
            'type': 'message_new',
            'secret': 'sec',
            'event_id': 'evt-1',
            'object': {'message': {'from_id': 1, 'text': 'Hi', 'fwd_messages': []}},
        }
        r = self.post(payload)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), 'ok')

    def test_duplicate(self):
        payload = {
            'type': 'message_new',
            'secret': 'sec',
            'event_id': 'evt-dup',
            'object': {'message': {'from_id': 2, 'text': 'x', 'fwd_messages': []}},
        }
        self.post(payload)
        r = self.post(payload)
        self.assertEqual(r.status_code, 200)

    def test_ignore_forwarded(self):
        payload = {
            'type': 'message_new',
            'secret': 'sec',
            'event_id': 'evt-fwd',
            'object': {'message': {
                'from_id': 3, 'text': 'x', 'fwd_messages': [{'text': 'y'}]
            }},
        }
        r = self.post(payload)
        self.assertEqual(r.status_code, 200)