from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    display_name = models.CharField(max_length=150, blank=True)
    is_operator = models.BooleanField(default=False)
    vk_id = models.BigIntegerField(null=True, blank=True, unique=True)
    is_on_shift = models.BooleanField(default=False)
