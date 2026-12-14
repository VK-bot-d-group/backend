from django.test import SimpleTestCase, override_settings

from support.utils.nicknames import make_guest_nickname

TEST_KEY = 'test-secret'


class GuestNicknameTests(SimpleTestCase):
    def setUp(self):
        # Кэш lru_cache живёт между тестами — сбрасываем, чтобы
        # тесты не влияли друг на друга.
        make_guest_nickname.cache_clear()
        self.addCleanup(make_guest_nickname.cache_clear)

    @override_settings(NICKNAME_HMAC_KEY=TEST_KEY)
    def test_format(self):
        name = make_guest_nickname(12345)
        self.assertRegex(name, r'^Гость #[0-9A-F]{6}$')

    @override_settings(NICKNAME_HMAC_KEY=TEST_KEY)
    def test_deterministic(self):
        a = make_guest_nickname(12345)
        b = make_guest_nickname(12345)
        self.assertEqual(a, b)

    @override_settings(NICKNAME_HMAC_KEY=TEST_KEY)
    def test_int_and_str_give_same_result(self):
        a = make_guest_nickname(12345)
        b = make_guest_nickname('12345')
        self.assertEqual(a, b)

    @override_settings(NICKNAME_HMAC_KEY=TEST_KEY)
    def test_different_vk_ids(self):
        a = make_guest_nickname(111)
        b = make_guest_nickname(222)
        self.assertNotEqual(a, b)

    @override_settings(NICKNAME_HMAC_KEY='secret-two')
    def test_key_change_changes_nickname(self):
        with override_settings(NICKNAME_HMAC_KEY='secret-one'):
            make_guest_nickname.cache_clear()
            a = make_guest_nickname(12345)
        make_guest_nickname.cache_clear()
        b = make_guest_nickname(12345)
        self.assertNotEqual(a, b)

    def test_none_vk_id_raises(self):
        with self.assertRaises(ValueError):
            make_guest_nickname(None)

    @override_settings(NICKNAME_HMAC_KEY=TEST_KEY)
    def test_empty_vk_id_raises(self):
        with self.assertRaises(ValueError):
            make_guest_nickname('   ')


class SupportAppConfigTest(SimpleTestCase):
    @override_settings(NICKNAME_HMAC_KEY='')
    def test_ready_fails_without_key(self):
        from django.core.exceptions import ImproperlyConfigured

        from support.apps import SupportConfig

        with self.assertRaises(ImproperlyConfigured):
            SupportConfig.create('support').ready()
