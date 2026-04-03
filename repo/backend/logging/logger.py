"""
Centralized structured logger with automatic redaction of sensitive data.
Format: [module][action] message
"""
import logging
import re
import sys


REDACT_PATTERNS = [
    (re.compile(r'(password["\s:=]+)[^\s,}"\']+', re.IGNORECASE), r'\1[REDACTED]'),
    (re.compile(r'(token["\s:=]+)[^\s,}"\']+', re.IGNORECASE), r'\1[REDACTED]'),
    (re.compile(r'(secret["\s:=]+)[^\s,}"\']+', re.IGNORECASE), r'\1[REDACTED]'),
    (re.compile(r'(ssn["\s:=]+)\d[\d\-]+', re.IGNORECASE), r'\1[REDACTED]'),
    (re.compile(r'(authorization["\s:=]+)[^\s,}"\']+', re.IGNORECASE), r'\1[REDACTED]'),
]


class RedactingFormatter(logging.Formatter):
    def format(self, record):
        message = super().format(record)
        for pattern, replacement in REDACT_PATTERNS:
            message = pattern.sub(replacement, message)
        return message


def setup_logging(level='INFO'):
    formatter = RedactingFormatter(
        '[%(asctime)s][%(name)s][%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger('dormsafe')
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.handlers.clear()
    root.addHandler(handler)
    return root


def get_logger(module_name):
    return logging.getLogger(f'dormsafe.{module_name}')
