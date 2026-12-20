"""Transactional storage operations for the shared plant-type inventory."""

import contextlib
import dataclasses
import datetime
import sqlite3
import typing

import garden.validation


@dataclasses.dataclass(frozen=True)
class PlantType:
    """A plant type and its shared care profile."""

    id: int
    name: str
    count: int
    watering_interval_days: int
    last_watered_at: datetime.date
    frost_sensitive: bool


@dataclasses.dataclass(frozen=True)
class WateringLog:
    """A dated watering-history entry."""

    id: int
    scope: str
    plant_type_id: int | None
    watered_at: datetime.date


class TypeNotFoundError(LookupError):
    """Raised when an inventory operation selects a missing plant type."""


class StalePlantTypeError(RuntimeError):
    """Raised when a selected plant type changed before an action was saved."""


class ConfirmationRequiredError(ValueError):
    """Raised when a destructive operation lacks explicit confirmation."""


class SimilarTypeNameConfirmationRequired(ValueError):
    """Raised when a type name is similar to an existing name."""

    def __init__(self, similar_names: typing.Iterable[str]) -> None:
        """Store the names that require an explicit save confirmation.

        Args:
            similar_names: Existing display names similar to the proposed name.
        """
        self.similar_names = tuple(similar_names)
        names = ", ".join(f"'{name}'" for name in self.similar_names)
        super().__init__(f"Confirm saving this similar plant type: {names}.")


@contextlib.contextmanager
def _write_transaction(
    connection: sqlite3.Connection,
) -> typing.Iterator[None]:
    """Serialize a write and roll it back if any operation fails."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield
        connection.commit()
    except Exception:
        connection.rollback()
        raise


def create_type(
    connection: sqlite3.Connection,
    name: str,
    count: object,
    watering_interval_days: object,
    last_watered_at: str,
    frost_sensitive: object = False,
    *,
    allow_similar: bool = False,
    today: datetime.date | None = None,
) -> PlantType:
    """Create a plant type after rechecking its name within a write transaction.

    Args:
        connection: Initialized database connection.
        name: Display name for the type.
        count: Positive plant count.
        watering_interval_days: Positive care interval in days.
        last_watered_at: Last-watered date in `YYYY-MM-DD` format.
        frost_sensitive: Optional frost-sensitivity flag, defaulting to false.
        allow_similar: Explicit confirmation to save a similar name.
        today: Optional local date for deterministic validation and tests.

    Returns:
        The newly created plant type.

    Raises:
        garden.validation.DuplicateTypeNameError: If the name already exists.
        SimilarTypeNameConfirmationRequired: If a similar name needs approval.
        ValueError: If any supplied field is invalid.
    """
    values = _validate_type_fields(
        name,
        count,
        watering_interval_days,
        last_watered_at,
        frost_sensitive,
        today,
    )

    with _write_transaction(connection):
        existing_types = _existing_type_names(connection)
        garden.validation.assert_unique_type_name(
            values[0],
            existing_types,
        )
        similar_names = garden.validation.find_similar_type_names(
            values[0],
            existing_types,
        )
        if similar_names and not allow_similar:
            raise SimilarTypeNameConfirmationRequired(similar_names)

        cursor = connection.execute(
            """
            INSERT INTO plant_types (
                name,
                count,
                frost_sensitive,
                watering_interval_days,
                last_watered_at
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                values[0],
                values[1],
                values[4],
                values[2],
                values[3].isoformat(),
            ),
        )
        return _get_type(connection, cursor.lastrowid)


def update_type(
    connection: sqlite3.Connection,
    type_id: int,
    name: str,
    count: object,
    watering_interval_days: object,
    last_watered_at: str,
    frost_sensitive: object = False,
    *,
    allow_similar: bool = False,
    today: datetime.date | None = None,
    expected_type: PlantType | None = None,
) -> PlantType:
    """Update a shared type profile without adding a watering-history entry.

    Args:
        connection: Initialized database connection.
        type_id: ID of the type being edited.
        name: New display name.
        count: Positive plant count.
        watering_interval_days: Positive care interval in days.
        last_watered_at: Corrected date in `YYYY-MM-DD` format.
        frost_sensitive: Frost-sensitivity setting.
        allow_similar: Explicit confirmation to save a similar name.
        today: Optional local date for deterministic validation and tests.
        expected_type: Snapshot that must still match before applying changes.

    Returns:
        The updated plant type.

    Raises:
        TypeNotFoundError: If the type no longer exists.
        StalePlantTypeError: If the type changed after the edit form opened.
        garden.validation.DuplicateTypeNameError: If the name already exists.
        SimilarTypeNameConfirmationRequired: If a similar name needs approval.
        ValueError: If any supplied field is invalid.
    """
    values = _validate_type_fields(
        name,
        count,
        watering_interval_days,
        last_watered_at,
        frost_sensitive,
        today,
    )

    with _write_transaction(connection):
        current_type = _get_type(connection, type_id)
        if expected_type is not None and current_type != expected_type:
            raise StalePlantTypeError(
                "This plant type changed since this form was opened."
            )
        existing_types = _existing_type_names(connection)
        garden.validation.assert_unique_type_name(
            values[0],
            existing_types,
            exclude_id=type_id,
        )
        similar_names = garden.validation.find_similar_type_names(
            values[0],
            existing_types,
            exclude_id=type_id,
        )
        if similar_names and not allow_similar:
            raise SimilarTypeNameConfirmationRequired(similar_names)

        connection.execute(
            """
            UPDATE plant_types
            SET name = ?,
                count = ?,
                frost_sensitive = ?,
                watering_interval_days = ?,
                last_watered_at = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                values[0],
                values[1],
                values[4],
                values[2],
                values[3].isoformat(),
                type_id,
            ),
        )
        return _get_type(connection, type_id)


def get_type(connection: sqlite3.Connection, type_id: int) -> PlantType:
    """Return one type or raise if it is no longer in the inventory.

    Args:
        connection: Initialized database connection.
        type_id: ID of the requested type.

    Returns:
        The matching plant type.

    Raises:
        TypeNotFoundError: If no type has the supplied ID.
    """
    return _get_type(connection, type_id)


def list_types(connection: sqlite3.Connection) -> list[PlantType]:
    """Return all types in a stable display-name order.

    Args:
        connection: Initialized database connection.

    Returns:
        Plant types ordered by case-insensitive display name.
    """
    rows = connection.execute(
        """
        SELECT id, name, count, watering_interval_days, last_watered_at,
               frost_sensitive
        FROM plant_types
        ORDER BY name COLLATE NOCASE, name, id
        """
    )
    return [_plant_type_from_row(row) for row in rows]


def water_type(
    connection: sqlite3.Connection,
    type_id: int,
    watered_at: str | datetime.date | None = None,
    *,
    today: datetime.date | None = None,
) -> PlantType:
    """Update a type's watering date and append linked history atomically.

    Args:
        connection: Initialized database connection.
        type_id: ID of the type being watered.
        watered_at: Selected date, defaulting to the server-local date.
        today: Optional local date for deterministic validation and tests.

    Returns:
        The updated plant type.

    Raises:
        TypeNotFoundError: If the type no longer exists.
        ValueError: If the watering date is invalid or in the future.
        sqlite3.Error: If either database write fails.
    """
    current_date = today if today is not None else datetime.date.today()
    if watered_at is None:
        date_text = current_date.isoformat()
    elif isinstance(watered_at, datetime.date):
        date_text = watered_at.isoformat()
    else:
        date_text = watered_at
    watering_date = garden.validation.validate_last_watered_date(
        date_text,
        today=current_date,
    )

    with _write_transaction(connection):
        _get_type(connection, type_id)
        connection.execute(
            """
            UPDATE plant_types
            SET last_watered_at = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (watering_date.isoformat(), type_id),
        )
        connection.execute(
            """
            INSERT INTO watering_logs (scope, plant_type_id, watered_at)
            VALUES ('type', ?, ?)
            """,
            (type_id, watering_date.isoformat()),
        )
        return _get_type(connection, type_id)


def list_watering_history(
    connection: sqlite3.Connection,
    type_id: int | None = None,
) -> list[WateringLog]:
    """Return watering-history entries, optionally limited to one type.

    Args:
        connection: Initialized database connection.
        type_id: Optional type ID to filter history.

    Returns:
        Watering entries ordered by date and insertion ID.
    """
    if type_id is None:
        rows = connection.execute(
            """
            SELECT id, scope, plant_type_id, watered_at
            FROM watering_logs
            ORDER BY watered_at, id
            """
        )
    else:
        rows = connection.execute(
            """
            SELECT id, scope, plant_type_id, watered_at
            FROM watering_logs
            WHERE plant_type_id = ?
            ORDER BY watered_at, id
            """,
            (type_id,),
        )
    return [_watering_log_from_row(row) for row in rows]


def delete_type(
    connection: sqlite3.Connection,
    type_id: int,
    *,
    confirmed: bool = False,
    expected_type: PlantType | None = None,
) -> PlantType:
    """Delete a type and its linked history only after explicit confirmation.

    Args:
        connection: Initialized database connection.
        type_id: ID of the type being removed.
        confirmed: Explicit confirmation to remove the type and its history.
        expected_type: Snapshot that must still match before removal.

    Returns:
        The removed type, for confirmation messaging.

    Raises:
        ConfirmationRequiredError: If deletion was not confirmed.
        TypeNotFoundError: If the type no longer exists.
        StalePlantTypeError: If the selected type changed before confirmation.
        sqlite3.Error: If deletion fails.
    """
    if not confirmed:
        raise ConfirmationRequiredError(
            "Confirm removal before deleting the plant type and its history."
        )

    with _write_transaction(connection):
        removed_type = _get_type(connection, type_id)
        if expected_type is not None and removed_type != expected_type:
            raise StalePlantTypeError(
                "This plant type changed before removal was confirmed."
            )
        connection.execute(
            "DELETE FROM plant_types WHERE id = ?",
            (type_id,),
        )
        return removed_type


def _validate_type_fields(
    name: str,
    count: object,
    watering_interval_days: object,
    last_watered_at: str,
    frost_sensitive: object,
    today: datetime.date | None,
) -> tuple[str, int, int, datetime.date, bool]:
    """Validate and normalize fields shared by create and update."""
    return (
        garden.validation.validate_type_name(name),
        garden.validation.validate_positive_integer(count, "Count"),
        garden.validation.validate_positive_integer(
            watering_interval_days,
            "Watering interval",
        ),
        garden.validation.validate_last_watered_date(
            last_watered_at,
            today=today,
        ),
        garden.validation.validate_frost_sensitivity(frost_sensitive),
    )


def _existing_type_names(
    connection: sqlite3.Connection,
) -> list[tuple[int, str]]:
    """Return current IDs and display names for normalized name checks."""
    return connection.execute(
        "SELECT id, name FROM plant_types ORDER BY id"
    ).fetchall()


def _get_type(connection: sqlite3.Connection, type_id: int) -> PlantType:
    """Fetch a type row or raise when it no longer exists."""
    row = connection.execute(
        """
        SELECT id, name, count, watering_interval_days, last_watered_at,
               frost_sensitive
        FROM plant_types
        WHERE id = ?
        """,
        (type_id,),
    ).fetchone()
    if row is None:
        raise TypeNotFoundError(f"Plant type {type_id} no longer exists.")
    return _plant_type_from_row(row)


def _plant_type_from_row(row: tuple[object, ...]) -> PlantType:
    """Convert a selected plant-type row into its public value object."""
    return PlantType(
        id=row[0],
        name=row[1],
        count=row[2],
        watering_interval_days=row[3],
        last_watered_at=datetime.date.fromisoformat(row[4]),
        frost_sensitive=bool(row[5]),
    )


def _watering_log_from_row(row: tuple[object, ...]) -> WateringLog:
    """Convert a selected watering-history row into its public value object."""
    return WateringLog(
        id=row[0],
        scope=row[1],
        plant_type_id=row[2],
        watered_at=datetime.date.fromisoformat(row[3]),
    )
