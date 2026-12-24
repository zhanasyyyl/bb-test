"""Readable random passwords for student accounts, such as "bafodi42"."""
import secrets

CONSONANTS = 'bcdfghjklmnprstvwxyz'
VOWELS = 'aeiou'


def generate_password():
    """Three consonant-vowel pairs and a two-digit number (10-99): 8 characters, lowercase.

    A port of the PHP randomPassword($len = 8, $ucfirst = false, $spchar = false),
    using secrets (like PHP's random_int) rather than the predictable random module.
    """
    pairs = ''.join(secrets.choice(CONSONANTS) + secrets.choice(VOWELS) for _ in range(3))
    return pairs + str(10 + secrets.randbelow(90))
