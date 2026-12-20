"""Tests for Discord-independent command behavior and confirmations."""

import datetime
import sqlite3

import pytest

import garden.command_flows
import garden.inventory
import garden.persistence

SERVER_ID = 10
CHANNEL_ID = 20
OWNER = 30


@pytest.fixture
def database(tmp_path):
    """Provide an initialized database for command-flow tests."""
    connection = garden.persistence.connect(tmp_path / "garden.db")
    garden.persistence.initialize_schema(connection)
    yield connection
    connection.close()


@pytest.fixture
def context():
    """Provide an authorized command context."""
    return garden.command_flows.CommandContext(
        user_id=OWNER,
        guild_id=SERVER_ID,
        channel_id=CHANNEL_ID,
    )


def make_flows(database, clock=None):
    """Create the command service for the configured private channel."""
    return garden.command_flows.CommandFlows(
        database,
        SERVER_ID,
        CHANNEL_ID,
        clock=clock,
    )


def create_type(database, name):
    """Insert a valid test type directly through the inventory service."""
    return garden.inventory.create_type(
        database,
        name,
        count=3,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
        allow_similar=True,
    )


def test_list_shows_actionable_empty_state(database, context):
    """Explain how to add the first type when the inventory is empty."""
    result = make_flows(database).list_types(context)

    assert result.messages == (
        "No plant types yet. Use /plant add to add the first type.",
    )
    assert result.mentions_disabled is True


def test_list_formats_profiles_in_an_aligned_monospace_table(database, context):
    """Display plant details in aligned table columns."""
    create_type(database, "Apple")
    create_type(database, "Pear")

    result = make_flows(database).list_types(context)
    message = result.messages[0]

    assert message.startswith("Garden inventory (2 plant types):\n```text\n")
    assert (
        "Plant type | Count | Water interval | Frost | Last watered" in message
    )
    assert "Apple      | 3     | 7 days         | No    | 2026-12-16" in message
    assert "Pear       | 3     | 7 days         | No    | 2026-12-16" in message
    assert message.endswith("\n```")


def test_wrong_channel_rejects_without_revealing_inventory(database, context):
    """Reject requests outside the configured channel without listing data."""
    create_type(database, "Secret peach trees")
    wrong_channel = garden.command_flows.CommandContext(
        user_id=OWNER,
        guild_id=SERVER_ID,
        channel_id=CHANNEL_ID + 1,
    )

    result = make_flows(database).list_types(wrong_channel)

    assert result.messages == (
        "Use garden commands in the configured private channel.",
    )
    assert "Secret" not in " ".join(result.messages)


def test_wrong_channel_cannot_add_a_type(database, context):
    """Reject an outside-channel write before touching the inventory."""
    wrong_channel = garden.command_flows.CommandContext(
        user_id=OWNER,
        guild_id=SERVER_ID + 1,
        channel_id=CHANNEL_ID,
    )

    result = make_flows(database).add_type(
        wrong_channel,
        "Peach",
        count=1,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
    )

    assert "configured private channel" in result.messages[0]
    assert garden.inventory.list_types(database) == []


def test_add_type_creates_and_disables_mentions_from_user_names(
    database, context
):
    """Confirm an add and mark user-controlled mentions as disabled."""
    result = make_flows(database).add_type(
        context,
        "@everyone Peach",
        count="2",
        watering_interval_days="7",
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )

    assert result.messages == (
        "Added @everyone Peach: 2 plants; water every 7 days; "
        "frost-sensitive: no; last watered: 2026-12-16.",
    )
    assert result.mentions_disabled is True
    assert garden.inventory.list_types(database)[0].name == "@everyone Peach"


def test_invalid_add_returns_next_step_without_partial_write(database, context):
    """Return actionable validation feedback and leave storage unchanged."""
    result = make_flows(database).add_type(
        context,
        "Peach",
        count="many",
        watering_interval_days="7",
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )

    assert "Count must be a whole number." in result.messages[0]
    assert garden.inventory.list_types(database) == []


def test_failed_storage_write_returns_a_safe_retry_message(
    database, context, monkeypatch
):
    """Report write failures without exposing SQLite details."""

    def fail_to_create(*_args, **_kwargs):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(garden.inventory, "create_type", fail_to_create)
    result = make_flows(database).add_type(
        context,
        "Peach",
        count=1,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
    )

    assert "couldn't complete that change" in result.messages[0]
    assert "no partial changes were made" in result.messages[0]
    assert "database is locked" not in result.messages[0]


def test_duplicate_add_explains_that_the_name_is_already_used(
    database, context
):
    """Reject an exact normalized duplicate without replacing the type."""
    create_type(database, "Peach")

    result = make_flows(database).add_type(
        context,
        " peach ",
        count=1,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )

    assert "already exists" in result.messages[0]
    assert len(garden.inventory.list_types(database)) == 1


def test_similar_add_requires_confirmation_from_the_initiator(
    database, context
):
    """Let only the initiating user confirm a similar-name creation."""
    create_type(database, "Peach trees")
    flows = make_flows(database)
    warning = flows.add_type(
        context,
        "Peach tree",
        count=2,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )

    assert warning.confirmation_id is not None
    assert "Peach trees" in warning.messages[0]
    assert "Confirm or cancel" in warning.messages[0]
    assert len(garden.inventory.list_types(database)) == 1

    other_user = garden.command_flows.CommandContext(
        user_id=OWNER + 1,
        guild_id=SERVER_ID,
        channel_id=CHANNEL_ID,
    )
    denied = flows.confirm(other_user, warning.confirmation_id)
    assert "Only the person who started" in denied.messages[0]
    assert len(garden.inventory.list_types(database)) == 1

    confirmed = flows.confirm(context, warning.confirmation_id)
    assert confirmed.messages == (
        "Added Peach tree: 2 plants; water every 7 days; "
        "frost-sensitive: no; last watered: 2026-12-16.",
    )
    assert len(garden.inventory.list_types(database)) == 2


def test_cancelled_similar_add_makes_no_change(database, context):
    """Cancel a similar-name confirmation without writing a type."""
    create_type(database, "Peach trees")
    flows = make_flows(database)
    warning = flows.add_type(
        context,
        "Peach tree",
        count=2,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )

    result = flows.cancel(context, warning.confirmation_id)

    assert result.messages == ("Cancelled; nothing was changed.",)
    assert len(garden.inventory.list_types(database)) == 1
    assert (
        flows.confirm(context, warning.confirmation_id).messages[0]
        == "This confirmation expired or is no longer available. Start again."
    )


def test_expired_or_restarted_confirmations_make_no_change(database, context):
    """Reject expired confirmations and tokens not held after a restart."""
    now = [100.0]
    flows = garden.command_flows.CommandFlows(
        database,
        SERVER_ID,
        CHANNEL_ID,
        confirmation_timeout_seconds=10,
        clock=lambda: now[0],
    )
    create_type(database, "Peach trees")
    warning = flows.add_type(
        context,
        "Peach tree",
        count=2,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )

    now[0] = 111.0
    expired = flows.confirm(context, warning.confirmation_id)
    assert "expired" in expired.messages[0]

    restarted = make_flows(database)
    stale = restarted.confirm(context, warning.confirmation_id)
    assert "no longer available" in stale.messages[0]
    assert len(garden.inventory.list_types(database)) == 1


def test_expired_confirmation_can_be_discarded_when_its_view_times_out(
    database, context
):
    """Remove expired pending actions when their Discord views time out."""
    now = [100.0]
    flows = garden.command_flows.CommandFlows(
        database,
        SERVER_ID,
        CHANNEL_ID,
        confirmation_timeout_seconds=10,
        clock=lambda: now[0],
    )
    create_type(database, "Peach trees")
    warning = flows.add_type(
        context,
        "Peach tree",
        count=2,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )
    now[0] = 111.0

    assert flows.expire_confirmation(warning.confirmation_id)
    assert not flows.expire_confirmation(warning.confirmation_id)
    assert (
        "no longer available"
        in flows.confirm(context, warning.confirmation_id).messages[0]
    )


def test_remove_names_type_and_history_before_confirmation(database, context):
    """Name the affected type and linked history in the removal warning."""
    created = create_type(database, "Peach trees")
    garden.inventory.water_type(
        database,
        created.id,
        "2026-12-18",
        today=datetime.date(2026, 12, 19),
    )
    flows = make_flows(database)

    warning = flows.remove_type(context, created.id)

    assert "Peach trees" in warning.messages[0]
    assert "watering history will also be deleted" in warning.messages[0]
    assert warning.confirmation_id is not None
    assert len(garden.inventory.list_watering_history(database)) == 1

    other_user = garden.command_flows.CommandContext(
        user_id=OWNER + 1,
        guild_id=SERVER_ID,
        channel_id=CHANNEL_ID,
    )
    denied = flows.confirm(other_user, warning.confirmation_id)
    assert "Only the person who started" in denied.messages[0]
    assert len(garden.inventory.list_types(database)) == 1

    removed = flows.confirm(context, warning.confirmation_id)
    assert removed.messages == (
        "Removed Peach trees and its watering history.",
    )
    assert garden.inventory.list_types(database) == []
    assert garden.inventory.list_watering_history(database) == []


def test_stale_remove_confirmation_cannot_delete_a_replacement_type(
    database, context
):
    """Leave a replacement record intact when an earlier prompt is confirmed."""
    original = create_type(database, "Apple")
    flows = make_flows(database)
    warning = flows.remove_type(context, original.id)

    garden.inventory.delete_type(database, original.id, confirmed=True)
    replacement = create_type(database, "Banana")
    result = flows.confirm(context, warning.confirmation_id)

    assert "no longer available" in result.messages[0]
    assert garden.inventory.list_types(database) == [replacement]


def test_similar_rename_confirmation_rechecks_uniqueness(database, context):
    """Reject a newly conflicting name when a pending rename is confirmed."""
    original = create_type(database, "Peach trees")
    target = create_type(database, "Apple")
    flows = make_flows(database)

    warning = flows.edit_type(
        context,
        target.id,
        name="Peach tree",
        count=target.count,
        watering_interval_days=target.watering_interval_days,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )
    assert warning.confirmation_id is not None

    create_type(database, "Peach tree")
    result = flows.confirm(context, warning.confirmation_id)

    assert "already exists" in result.messages[0]
    assert garden.inventory.get_type(database, target.id) == target
    assert garden.inventory.get_type(database, original.id) == original


def test_edit_type_confirms_the_updated_profile(database, context):
    """Return the changed care values after a successful edit."""
    created = create_type(database, "Peach")

    result = make_flows(database).edit_type(
        context,
        created.id,
        name="Peach",
        count=5,
        watering_interval_days=10,
        last_watered_at="2026-12-17",
        frost_sensitive=True,
        today=datetime.date(2026, 12, 19),
    )

    assert result.messages == (
        "Updated Peach: 5 plants; water every 10 days; "
        "frost-sensitive: yes; last watered: 2026-12-17.",
    )


def test_water_confirms_type_and_selected_or_default_date(database, context):
    """Report the type and recorded date after watering."""
    created = create_type(database, "Peach trees")
    flows = make_flows(database)

    result = flows.water_type(
        context,
        created.id,
        "2026-12-18",
        today=datetime.date(2026, 12, 19),
    )

    assert result.messages == (
        "Recorded watering for Peach trees on 2026-12-18.",
    )
    assert garden.inventory.list_watering_history(database, created.id)[
        0
    ].watered_at == datetime.date(2026, 12, 18)


def test_missing_selected_type_returns_recovery_guidance(database, context):
    """Explain how to recover when the selected type is no longer present."""
    result = make_flows(database).water_type(
        context,
        123,
        today=datetime.date(2026, 12, 19),
    )

    assert "no longer available" in result.messages[0]
    assert "Refresh the list" in result.messages[0]
    assert garden.inventory.list_types(database) == []


def test_list_formats_care_settings_and_splits_long_output(database, context):
    """List every care field and keep messages below the response limit."""
    for index in range(40):
        name = f"Plant {index:02}" + ("x" * 90)
        garden.inventory.create_type(
            database,
            name,
            count=index + 1,
            watering_interval_days=7,
            last_watered_at="2026-12-16",
            today=datetime.date(2026, 12, 19),
            allow_similar=True,
        )

    result = make_flows(database).list_types(context)

    assert len(result.messages) > 1
    assert all(len(message) <= 1800 for message in result.messages)
    assert all(message.endswith("\n```") for message in result.messages)
    output = "\n".join(result.messages)
    assert "Plant 00" in output
    assert "Garden inventory (40 plant types)" in output
    assert "Plant type" in output
    assert "Count" in output
    assert "Water interval" in output
    assert "Frost" in output
    assert "7 days" in output
    assert "No" in output
    assert "2026-12-16" in output


def test_large_similar_name_warning_fits_discord_message_limit(
    database, context
):
    """Cap the warning detail while retaining explicit confirmation guidance."""
    for index in range(30):
        create_type(
            database,
            "P" * 90 + f"{index:010}",
        )
    flows = make_flows(database)

    warning = flows.add_type(
        context,
        "P" * 90 + "candidate",
        count=1,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )

    assert warning.confirmation_id is not None
    assert len(warning.messages[0]) <= 1800
    assert "more similar type" in warning.messages[0]
    assert "Confirm or cancel" in warning.messages[0]


def test_autocomplete_returns_matching_names_only_in_configured_channel(
    database, context
):
    """Suggest matching types without exposing choices in other channels."""
    create_type(database, "Peach trees")
    create_type(database, "Apple")
    flows = make_flows(database)

    assert flows.autocomplete(context, "pea").suggestions == ("Peach trees",)

    wrong_channel = garden.command_flows.CommandContext(
        user_id=OWNER,
        guild_id=SERVER_ID,
        channel_id=CHANNEL_ID + 1,
    )
    assert flows.autocomplete(wrong_channel, "pea").suggestions == ()


def test_storage_errors_return_a_clear_retry_message(
    database, context, monkeypatch
):
    """Translate database failures into an actionable response."""
    flows = make_flows(database)

    def fail_to_list(_connection):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(garden.inventory, "list_types", fail_to_list)

    result = flows.list_types(context)

    assert "couldn't read the inventory" in result.messages[0]
    assert "Try again" in result.messages[0]
