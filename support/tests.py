from django.test import TestCase, override_settings
from support.utils.nicknames import generate_nickname

class NicknameTest(TestCase):
    def test_deterministic(self):
        self.assertEqual(generate_nickname(123), generate_nickname(123))

    def test_unique(self):
        self.assertNotEqual(generate_nickname(123), generate_nickname(456))

    def test_format(self):
        nick = generate_nickname(123)
        self.assertTrue(nick.startswith("Гость #"))
        code = nick.replace("Гость #", "")
        self.assertEqual(len(code), 4)
        self.assertTrue(all(c in "0123456789ABCDEF" for c in code))

    def test_secret_key_changes_result(self):
        default_nick = generate_nickname(123)
        with override_settings(SECRET_KEY="another-secret-key"):
            self.assertNotEqual(default_nick, generate_nickname(123))