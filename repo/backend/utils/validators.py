"""Input validators for business rules."""
import re


def validate_password(password):
    """Validate password meets complexity requirements.
    Min 12 chars, must include upper, lower, number, symbol.
    Returns list of error messages (empty if valid).
    """
    errors = []
    if len(password) < 12:
        errors.append('Password must be at least 12 characters long.')
    if not re.search(r'[A-Z]', password):
        errors.append('Password must include at least one uppercase letter.')
    if not re.search(r'[a-z]', password):
        errors.append('Password must include at least one lowercase letter.')
    if not re.search(r'[0-9]', password):
        errors.append('Password must include at least one number.')
    if not re.search(r'[^A-Za-z0-9]', password):
        errors.append('Password must include at least one special character.')
    return errors


def validate_template_weights(items_weights):
    """Validate that template item weights sum to exactly 100.
    items_weights: list of int weights
    Returns error message or None.
    """
    total = sum(items_weights)
    if total != 100:
        return f'Template item weights must sum to 100, currently {total}.'
    return None


def validate_required_fields(data, required_fields):
    """Validate that all required fields are present and non-empty.
    Returns dict of field -> error message.
    """
    errors = {}
    for field in required_fields:
        value = data.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            errors[field] = f'{field.replace("_", " ").title()} is required.'
    return errors
