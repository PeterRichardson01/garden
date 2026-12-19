"""Validation and name matching for plant types."""

import collections.abc
import datetime
import difflib
import re

MAX_TYPE_NAME_LENGTH = 100
MAX_FIELD_VALUE = 2_147_483_647
SIMILAR_NAME_THRESHOLD = 0.80


class DuplicateTypeNameError(ValueError):
    """Raised when a plant type name matches an existing type."""


def validate_type_name(name: object) -> str:
    """Return a trimmed plant-type name after checking its length and content.

    Args:
        name: Value supplied as the plant-type name.

    Returns:
        The display name trimmed of surrounding whitespace.

    Raises:
        ValueError: If the value is not text, is blank, or exceeds 100 chars.
    """
    if not isinstance(name, str):
        raise ValueError("Plant type name must be text.")

    display_name = name.strip()
    if not display_name:
        raise ValueError("Plant type name cannot be blank.")
    if len(display_name) > MAX_TYPE_NAME_LENGTH:
        raise ValueError(
            f"Plant type name cannot exceed {MAX_TYPE_NAME_LENGTH} characters."
        )
    return display_name


def normalize_type_name(name: str) -> str:
    """Normalize a plant-type name for case-insensitive comparisons.

    Args:
        name: Display name to normalize.

    Returns:
        The name trimmed of surrounding whitespace and Unicode case-folded.
    """
    return name.strip().casefold()


def validate_positive_integer(value: object, field_name: str) -> int:
    """Parse a positive integer within the supported SQLite value range.

    Args:
        value: Integer or decimal text supplied for the field.
        field_name: Human-readable field label for validation messages.

    Returns:
        The parsed integer.

    Raises:
        ValueError: If the value is not a positive 32-bit integer.
    """
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a whole number.")
    if isinstance(value, int):
        parsed_value = value
    elif isinstance(value, str):
        text = value.strip()
        if not text.isascii() or not text.isdecimal():
            raise ValueError(f"{field_name} must be a whole number.")
        parsed_value = int(text)
    else:
        raise ValueError(f"{field_name} must be a whole number.")

    if not 1 <= parsed_value <= MAX_FIELD_VALUE:
        raise ValueError(
            f"{field_name} must be between 1 and {MAX_FIELD_VALUE}."
        )
    return parsed_value


def validate_last_watered_date(
    value: object, today: datetime.date | None = None
) -> datetime.date:
    """Parse a calendar date and reject dates after the supplied local date.

    Args:
        value: Date text in `YYYY-MM-DD` format.
        today: Optional local date for deterministic validation and tests.

    Returns:
        The parsed calendar date.

    Raises:
        ValueError: If the value is malformed or later than today.
    """
    if not isinstance(value, str):
        raise ValueError("Last-watered date must use YYYY-MM-DD format.")

    date_text = value.strip()
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", date_text) is None:
        raise ValueError("Last-watered date must use YYYY-MM-DD format.")

    try:
        parsed_date = datetime.date.fromisoformat(date_text)
    except ValueError as error:
        raise ValueError(
            "Last-watered date must be a valid calendar date."
        ) from error

    reference_date = today if today is not None else datetime.date.today()
    if parsed_date > reference_date:
        raise ValueError("Last-watered date cannot be in the future.")
    return parsed_date


def validate_frost_sensitivity(value: object = False) -> bool:
    """Validate the optional frost-sensitivity flag, defaulting to false.

    Args:
        value: Boolean frost-sensitivity setting.

    Returns:
        The supplied boolean value.

    Raises:
        ValueError: If the value is not a boolean.
    """
    if not isinstance(value, bool):
        raise ValueError("Frost sensitivity must be true or false.")
    return value


def assert_unique_type_name(
    name: str,
    existing_types: collections.abc.Iterable[tuple[int, str]],
    exclude_id: int | None = None,
) -> None:
    """Raise when a normalized name matches another stored type.

    Args:
        name: New or edited display name.
        existing_types: Existing type IDs and display names.
        exclude_id: Optional ID to exclude during a rename.

    Raises:
        DuplicateTypeNameError: If another type has the normalized name.
        ValueError: If the proposed name is invalid.
    """
    display_name = validate_type_name(name)
    normalized_name = normalize_type_name(display_name)
    for type_id, existing_name in existing_types:
        if type_id == exclude_id:
            continue
        if normalize_type_name(existing_name) == normalized_name:
            raise DuplicateTypeNameError(
                f"Plant type name '{display_name}' matches existing type "
                f"'{existing_name}'."
            )


def find_similar_type_names(
    name: str,
    existing_types: collections.abc.Iterable[tuple[int, str]],
    exclude_id: int | None = None,
) -> list[str]:
    """Find nonduplicate names whose similarity score reaches the threshold.

    Args:
        name: Proposed display name.
        existing_types: Existing type IDs and display names.
        exclude_id: Optional ID to exclude during a rename.

    Returns:
        Similar existing display names in their input order.

    Raises:
        ValueError: If the proposed name is invalid.
    """
    normalized_name = normalize_type_name(validate_type_name(name))
    similar_names = []
    for type_id, existing_name in existing_types:
        if type_id == exclude_id:
            continue
        normalized_existing_name = normalize_type_name(existing_name)
        if normalized_existing_name == normalized_name:
            continue
        similarity = difflib.SequenceMatcher(
            None,
            normalized_name,
            normalized_existing_name,
        ).ratio()
        if similarity >= SIMILAR_NAME_THRESHOLD:
            similar_names.append(existing_name)
    return similar_names
