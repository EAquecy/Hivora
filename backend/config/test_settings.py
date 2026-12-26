"""python manage.py test --settings=config.test_settings --parallel"""
import os

os.environ.setdefault("DEBUG", "1")

from .settings import *  # noqa: E402, F403

# Real password hashing is slow on purpose. Tests do not need that.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
