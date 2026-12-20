"""Tests for transactional plant-type inventory operations."""

import datetime
import sqlite3

import pytest

import garden.inventory
import garden.persistence
import garden.validation


@pytest.fixture
def database(tmp_path):
    """Provide an initialized database for inventory operations."""
    connection = garden.persistence.connect(tmp_path / "garden.db")
    garden.persistence.initialize_schema(connection)
    yield connection
    connection.close()


def create_type(connection, name="Peach trees", **overrides):
    """Create a plant type using representative valid field values."""
    values = {
        "name": name,
        "count": 3,
        "watering_interval_days": 7,
        "last_watered_at": "2026-12-16",
        "today": datetime.date(2026, 12, 19),
    }
    values.update(overrides)
    return garden.inventory.create_type(connection, **values)


def test_create_type_trims_and_persists_all_fields(database, tmp_path):
    """Persist a valid type with defaults and survive reopening the database."""
    created = create_type(database, name="  Peach trees  ")
    assert created.name == "Peach trees"
    assert created.count == 3
    assert created.watering_interval_days == 7
    assert created.last_watered_at == datetime.date(2026, 12, 16)
    assert created.frost_sensitive is False
    assert garden.inventory.list_types(database) == [created]

    database_path = tmp_path / "garden.db"
    reopened = garden.persistence.connect(database_path)
    try:
        assert garden.inventory.get_type(reopened, created.id) == created
    finally:
        reopened.close()


def test_create_type_rejects_exact_normalized_duplicates(database):
    """Reject case-folded duplicates without changing the inventory."""
    create_type(database, name="Straße")

    with pytest.raises(garden.validation.DuplicateTypeNameError):
        create_type(database, name=" STRASSE ")

    assert [item.name for item in garden.inventory.list_types(database)] == [
        "Straße"
    ]


def test_create_type_requires_confirmation_for_similar_names(database):
    """Require explicit confirmation before creating a similar type."""
    create_type(database)

    with pytest.raises(
        garden.inventory.SimilarTypeNameConfirmationRequired
    ) as error:
        create_type(database, name="Peach tree")

    assert error.value.similar_names == ("Peach trees",)
    assert len(garden.inventory.list_types(database)) == 1

    created = create_type(database, name="Peach tree", allow_similar=True)
    assert created.name == "Peach tree"
    assert len(garden.inventory.list_types(database)) == 2


def test_update_type_edits_profile_without_creating_history(database):
    """Update all shared care fields without recording a watering event."""
    created = create_type(database)

    updated = garden.inventory.update_type(
        database,
        created.id,
        name="  Peach  ",
        count=5,
        watering_interval_days=10,
        last_watered_at="2026-12-17",
        frost_sensitive=True,
        today=datetime.date(2026, 12, 19),
    )

    assert updated.name == "Peach"
    assert updated.count == 5
    assert updated.watering_interval_days == 10
    assert updated.last_watered_at == datetime.date(2026, 12, 17)
    assert updated.frost_sensitive is True
    assert garden.inventory.list_watering_history(database) == []


def test_update_type_rechecks_name_uniqueness_and_similarity(database):
    """Reject duplicates and require confirmation before a similar rename."""
    first = create_type(database, name="Peach trees")
    second = create_type(database, name="Apple")

    with pytest.raises(garden.validation.DuplicateTypeNameError):
        garden.inventory.update_type(
            database,
            second.id,
            name="PEACH TREES",
            count=second.count,
            watering_interval_days=second.watering_interval_days,
            last_watered_at="2026-12-16",
            today=datetime.date(2026, 12, 19),
        )

    with pytest.raises(
        garden.inventory.SimilarTypeNameConfirmationRequired
    ) as error:
        garden.inventory.update_type(
            database,
            second.id,
            name="Peach tree",
            count=second.count,
            watering_interval_days=second.watering_interval_days,
            last_watered_at="2026-12-16",
            today=datetime.date(2026, 12, 19),
        )
    assert error.value.similar_names == ("Peach trees",)
    assert garden.inventory.get_type(database, second.id) == second

    updated = garden.inventory.update_type(
        database,
        first.id,
        name="Peach trees",
        count=first.count,
        watering_interval_days=first.watering_interval_days,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )
    assert updated == first


def test_update_type_rejects_a_missing_type_without_writing(database):
    """Require the selected record to exist before saving changes."""
    with pytest.raises(garden.inventory.TypeNotFoundError):
        garden.inventory.update_type(
            database,
            123,
            name="Peach",
            count=1,
            watering_interval_days=7,
            last_watered_at="2026-12-16",
            today=datetime.date(2026, 12, 19),
        )

    assert garden.inventory.list_types(database) == []


def test_water_type_updates_date_and_adds_linked_history_atomically(database):
    """Store the selected watering date in the type and linked history."""
    created = create_type(database)

    watered = garden.inventory.water_type(
        database,
        created.id,
        "2026-12-18",
        today=datetime.date(2026, 12, 19),
    )
    history = garden.inventory.list_watering_history(database, created.id)

    assert watered.last_watered_at == datetime.date(2026, 12, 18)
    assert len(history) == 1
    assert history[0].plant_type_id == created.id
    assert history[0].watered_at == datetime.date(2026, 12, 18)
    assert history[0].scope == "type"


def test_water_type_defaults_to_today(database):
    """Use the server-local date when no watering date is provided."""
    created = create_type(database)

    watered = garden.inventory.water_type(
        database,
        created.id,
        today=datetime.date(2026, 12, 19),
    )

    assert watered.last_watered_at == datetime.date(2026, 12, 19)
    assert garden.inventory.list_watering_history(database, created.id)[
        0
    ].watered_at == datetime.date(2026, 12, 19)


def test_water_type_rolls_back_date_when_history_write_fails(database):
    """Keep the profile date unchanged if history insertion cannot complete."""
    created = create_type(database)
    database.execute(
        """
        CREATE TRIGGER reject_watering_log
        BEFORE INSERT ON watering_logs
        BEGIN
            SELECT RAISE(ABORT, 'history unavailable');
        END
        """
    )

    with pytest.raises(sqlite3.IntegrityError, match="history unavailable"):
        garden.inventory.water_type(
            database,
            created.id,
            "2026-12-18",
            today=datetime.date(2026, 12, 19),
        )

    assert garden.inventory.get_type(database, created.id) == created
    assert garden.inventory.list_watering_history(database, created.id) == []


def test_delete_type_requires_confirmation_and_removes_linked_history(database):
    """Preserve records before confirmation and cascade confirmed removal."""
    created = create_type(database)
    watered = garden.inventory.water_type(
        database,
        created.id,
        "2026-12-18",
        today=datetime.date(2026, 12, 19),
    )

    with pytest.raises(garden.inventory.ConfirmationRequiredError):
        garden.inventory.delete_type(database, created.id)

    assert garden.inventory.get_type(database, created.id) == watered
    assert (
        len(garden.inventory.list_watering_history(database, created.id)) == 1
    )

    deleted = garden.inventory.delete_type(
        database,
        created.id,
        confirmed=True,
    )
    assert deleted == watered
    assert garden.inventory.list_types(database) == []
    assert garden.inventory.list_watering_history(database) == []


def test_delete_type_reports_missing_records(database):
    """Reject confirmation for a type that no longer exists."""
    with pytest.raises(garden.inventory.TypeNotFoundError):
        garden.inventory.delete_type(database, 123, confirmed=True)


def test_water_type_reports_missing_records(database):
    """Reject watering when the selected type no longer exists."""
    with pytest.raises(garden.inventory.TypeNotFoundError):
        garden.inventory.water_type(
            database,
            123,
            "2026-12-18",
            today=datetime.date(2026, 12, 19),
        )
