from django.contrib.auth import get_user_model
from django.test import TestCase

User = get_user_model()


class UserModelTest(TestCase):
    def test_create_user(self):
        user = User.objects.create_user(
            username='testuser',
            password='testpassword',
            display_name='Тестовый оператор',
            vk_id=123456789,
        )

        self.assertEqual(user.display_name, 'Тестовый оператор')
        self.assertEqual(user.vk_id, 123456789)
        self.assertFalse(user.is_operator)
        self.assertFalse(user.is_on_shift)
        self.assertTrue(user.check_password('testpassword'))
