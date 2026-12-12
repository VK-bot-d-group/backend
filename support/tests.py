from django.test import SimpleTestCase

from support.utils.nicknames import make_guest_nickname


class GuestNicknameTests(SimpleTestCase):
    def test_format(self):
        name = make_guest_nickname(12345, secret_key='test-secret')
        self.assertRegex(name, r'^Гость #[0-9A-F]{4}$')

    def test_deterministic(self):
        a = make_guest_nickname(12345, secret_key='test-secret')
        b = make_guest_nickname(12345, secret_key='test-secret')
        self.assertEqual(a, b)

    def test_int_and_str_give_same_result(self):
        a = make_guest_nickname(12345, secret_key='test-secret')
        b = make_guest_nickname('12345', secret_key='test-secret')
        self.assertEqual(a, b)

    def test_different_vk_ids(self):
        a = make_guest_nickname(111, secret_key='test-secret')
        b = make_guest_nickname(222, secret_key='test-secret')
        self.assertNotEqual(a, b)

    def test_different_keys(self):
        a = make_guest_nickname(12345, secret_key='secret-one')
        b = make_guest_nickname(12345, secret_key='secret-two')
        self.assertNotEqual(a, b)

    def test_empty_key_raises(self):
        with self.assertRaises(ValueError):
            make_guest_nickname(12345, secret_key='')

    def test_none_vk_id_raises(self):
        with self.assertRaises(ValueError):
            make_guest_nickname(None, secret_key='test-secret')

    def test_empty_vk_id_raises(self):
        with self.assertRaises(ValueError):
            make_guest_nickname('   ', secret_key='test-secret')
