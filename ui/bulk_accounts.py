"""Creating several student accounts at once: account01, account02, ... with generated passwords."""
import re

from django.contrib.auth import password_validation
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import transaction

from .passwords import generate_password

LOGIN_PREFIX = 'account'
LOGIN_RE = re.compile(rf'^{LOGIN_PREFIX}(\d+)$')
MAX_ACCOUNTS = 100


def next_logins(count):
    """The next `count` free logins, numbered after the highest existing accountNN.

    Two digits at least (account01), longer past 99 (account100).
    """
    numbers = [int(m.group(1)) for m in
               (LOGIN_RE.match(u) for u in User.objects.filter(username__istartswith=LOGIN_PREFIX)
                .values_list('username', flat=True))
               if m]
    start = max(numbers, default=0) + 1
    return [f'{LOGIN_PREFIX}{n:02d}' for n in range(start, start + count)]


def preview(count):
    """[(login, password), ...] for the next `count` accounts. Nothing is saved."""
    return [(login, generate_password()) for login in next_logins(count)]


def credentials_text(accounts):
    """The clipboard text: "login" and "password" lines, a blank line between accounts."""
    return '\n\n'.join(f'{login}\n{password}' for login, password in accounts)


def create_accounts(accounts):
    """Creates the previewed accounts, all or none. Returns the users, or raises
    ValidationError if a login was taken since the preview or a password is invalid."""
    if not 1 <= len(accounts) <= MAX_ACCOUNTS:
        raise ValidationError(f'Create between 1 and {MAX_ACCOUNTS} accounts at a time.')
    logins = [login for login, _ in accounts]
    if len(set(l.lower() for l in logins)) != len(logins):
        raise ValidationError('The same login appears twice.')
    for login, password in accounts:
        if not LOGIN_RE.match(login):
            raise ValidationError(f'“{login}” is not an account login.')
        password_validation.validate_password(password, User(username=login))
    with transaction.atomic():
        taken = [u for u in logins if User.objects.filter(username__iexact=u).exists()]
        if taken:
            raise ValidationError(f'Already taken: {", ".join(taken)}. Preview again for new logins.')
        return [User.objects.create_user(login, password=password) for login, password in accounts]
