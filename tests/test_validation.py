"""Tests for plant-type input validation and name matching."""

import datetime

import pytest

import garden.validation


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("  Peach Trees  ", "Peach Trees"),
        ("Straße", "Straße"),
    ],
)
def test_validate_type_name_trims_whitespace_and_preserves_display(
    name, expected
):
    """Return a trimmed display name without changing its capitalization."""
    assert garden.validation.validate_type_name(name) == expected


@pytest.mark.parametrize(
    "name",
    [
        "",
        "   ",
        "a" * 101,
        None,
    ],
)
def test_validate_type_name_rejects_blank_long_and_non_string_values(name):
    """Reject names outside the supported type-name shape."""
    with pytest.raises(ValueError):
        garden.validation.validate_type_name(name)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (1, 1),
        (" 17 ", 17),
        ("2147483647", 2147483647),
    ],
)
def test_validate_positive_integer_accepts_supported_values(value, expected):
    """Parse integer input within the supported positive 32-bit range."""
    assert (
        garden.validation.validate_positive_integer(value, "Count") == expected
    )


@pytest.mark.parametrize(
    "value",
    [
        0,
        -1,
        2147483648,
        "0",
        "1.5",
        "1_000",
        "",
        True,
        None,
    ],
)
def test_validate_positive_integer_rejects_invalid_values(value):
    """Reject non-integers, booleans, and values outside the supported range."""
    with pytest.raises(ValueError):
        garden.validation.validate_positive_integer(value, "Count")


def test_validate_last_watered_date_requires_iso_date_not_in_future():
    """Parse calendar dates and reject malformed or future values."""
    today = datetime.date(2026, 12, 19)

    assert garden.validation.validate_last_watered_date(
        "2026-12-19", today=today
    ) == datetime.date(2026, 12, 19)
    assert garden.validation.validate_last_watered_date(
        "2026-02-28", today=today
    ) == datetime.date(2026, 2, 28)

    for value in ("2026-2-03", "2026-02-30", "12/19/2026", "2026-12-20"):
        with pytest.raises(ValueError):
            garden.validation.validate_last_watered_date(value, today=today)


@pytest.mark.parametrize("value", [True, False])
def test_validate_frost_sensitivity_accepts_boolean(value):
    """Preserve an explicitly supplied frost-sensitivity setting."""
    assert garden.validation.validate_frost_sensitivity(value) is value


def test_validate_frost_sensitivity_defaults_to_false_and_rejects_non_boolean():
    """Default omitted sensitivity to false and reject non-boolean values."""
    assert garden.validation.validate_frost_sensitivity() is False
    with pytest.raises(ValueError):
        garden.validation.validate_frost_sensitivity("false")


def test_assert_unique_type_name_uses_trimmed_unicode_casefolding():
    """Reject normalized duplicates and preserve their stored display name."""
    with pytest.raises(
        garden.validation.DuplicateTypeNameError,
        match="STRASSE",
    ):
        garden.validation.assert_unique_type_name(
            "  STRASSE  ",
            [(1, "Straße")],
        )

    garden.validation.assert_unique_type_name("Rose", [(1, "roses")])


def test_assert_unique_type_name_excludes_the_type_being_renamed():
    """Allow a type to retain its name while checking a rename."""
    garden.validation.assert_unique_type_name(
        "PEACH",
        [(1, "Peach"), (2, "Apple")],
        exclude_id=1,
    )

    with pytest.raises(garden.validation.DuplicateTypeNameError):
        garden.validation.assert_unique_type_name(
            "Apple",
            [(1, "Peach"), (2, "Apple")],
            exclude_id=1,
        )


def test_find_similar_type_names_applies_threshold_and_exclusions():
    """Exclude exact matches and the edited type from similar-name results."""
    existing_types = [
        (1, "Peach trees"),
        (2, "Peach tree"),
        (3, "Cucumber"),
        (4, "Pine tree"),
    ]

    assert garden.validation.find_similar_type_names(
        "Peach tree",
        existing_types,
    ) == ["Peach trees"]
    assert (
        garden.validation.find_similar_type_names(
            "Peach tree",
            existing_types,
            exclude_id=1,
        )
        == []
    )


def test_find_similar_type_names_includes_names_at_the_similarity_threshold():
    """Treat a SequenceMatcher score of exactly 0.80 as similar."""
    assert garden.validation.find_similar_type_names(
        "abcde",
        [(1, "abxde")],
    ) == ["abxde"]
