"""Unit tests for input validators."""
import pytest
from backend.utils.validators import (
    validate_password, validate_template_weights, validate_required_fields
)


class TestPasswordValidation:
    def test_valid_password(self):
        errors = validate_password('MyP@ssword123')
        assert len(errors) == 0

    def test_too_short(self):
        errors = validate_password('Ab1!')
        assert any('12 characters' in e for e in errors)

    def test_missing_uppercase(self):
        errors = validate_password('mypassword1!!')
        assert any('uppercase' in e for e in errors)

    def test_missing_lowercase(self):
        errors = validate_password('MYPASSWORD1!!')
        assert any('lowercase' in e for e in errors)

    def test_missing_number(self):
        errors = validate_password('MyPassword!!!')
        assert any('number' in e for e in errors)

    def test_missing_special(self):
        errors = validate_password('MyPassword1234')
        assert any('special' in e for e in errors)

    def test_all_failures(self):
        errors = validate_password('abc')
        assert len(errors) >= 3


class TestTemplateWeights:
    def test_valid_weights(self):
        assert validate_template_weights([30, 30, 40]) is None

    def test_invalid_weights_under(self):
        error = validate_template_weights([30, 30, 30])
        assert error is not None
        assert '90' in error

    def test_invalid_weights_over(self):
        error = validate_template_weights([50, 50, 10])
        assert error is not None
        assert '110' in error

    def test_empty_weights(self):
        error = validate_template_weights([])
        assert error is not None


class TestRequiredFields:
    def test_all_present(self):
        data = {'name': 'Test', 'email': 'test@test.com'}
        errors = validate_required_fields(data, ['name', 'email'])
        assert len(errors) == 0

    def test_missing_fields(self):
        data = {'name': 'Test'}
        errors = validate_required_fields(data, ['name', 'email'])
        assert 'email' in errors

    def test_empty_string(self):
        data = {'name': '', 'email': 'test@test.com'}
        errors = validate_required_fields(data, ['name', 'email'])
        assert 'name' in errors
