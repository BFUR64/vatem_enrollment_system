from vatem.domain.validation import RegistrationInput, normalize_email, validate_registration


def test_email_normalization_is_case_insensitive():
    assert normalize_email("  Student@Example.TEST ") == "student@example.test"


def test_registration_rejects_invalid_phone_and_weak_password():
    result = validate_registration(
        RegistrationInput(
            first_name="Ana",
            last_name="Cruz",
            phone="555",
            email="ana@example.test",
            password="short",
        )
    )

    assert result.is_valid is False
    assert {"phone", "password"} <= result.errors.keys()


def test_registration_accepts_valid_input():
    result = validate_registration(
        RegistrationInput(
            first_name="Ana",
            last_name="Cruz",
            phone="+63 (917) 123-4567",
            email="Ana@Example.Test",
            password="secret123",
        )
    )

    assert result.is_valid is True
    assert result.normalized.email == "ana@example.test"
    assert result.normalized.phone == "+639171234567"
