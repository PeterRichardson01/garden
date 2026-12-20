"""Offline registration tests for the discord.py adapter."""

import asyncio
import datetime
import sqlite3
import types

import discord
import pytest

import garden.command_flows
import garden.config
import garden.discord_app
import garden.inventory
import garden.persistence

SERVER_ID = 123
CHANNEL_ID = 456


class FakeInteraction:
    """Capture modal replies without opening a Discord connection."""

    def __init__(self):
        """Initialize captured values and fake Discord interaction fields."""
        self.user = types.SimpleNamespace(id=789)
        self.guild_id = SERVER_ID
        self.channel_id = CHANNEL_ID
        self.sent_messages = []
        self.sent_modals = []
        self.response = self.Response(self.sent_messages)
        self.response.sent_modals = self.sent_modals

    class Response:
        """Capture the initial interaction response."""

        def __init__(self, sent_messages):
            """Initialize the response capture."""
            self.sent_messages = sent_messages

        def is_done(self):
            """Report whether the response has already been sent."""
            return False

        async def send_message(self, message, **_kwargs):
            """Capture one response message."""
            self.sent_messages.append(message)

        async def send_modal(self, modal):
            """Capture a modal opened by the interaction."""
            self.sent_modals.append(modal)


def make_client(tmp_path):
    """Create a bot client without starting a network connection."""
    connection = garden.persistence.connect(tmp_path / "garden.db")
    garden.persistence.initialize_schema(connection)
    config = garden.config.BotConfig(
        database_path=tmp_path / "garden.db",
        discord_token="test-token",
        guild_id=SERVER_ID,
        channel_id=CHANNEL_ID,
    )
    return garden.discord_app.create_bot(config, connection), connection


@pytest.mark.parametrize(
    ("command_name", "argument"),
    (
        ("add", "Rose"),
        ("edit", "Peach"),
        ("remove", "Peach"),
        ("water", "Peach"),
    ),
)
def test_lookup_storage_failures_do_not_trigger_a_second_inventory_read(
    command_name, argument, monkeypatch, tmp_path
):
    """Return a safe retry response instead of exposing a later read."""
    client, connection = make_client(tmp_path)
    garden.inventory.create_type(
        connection,
        "Peach",
        count=2,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )
    actual_list_types = garden.inventory.list_types
    calls = []

    def fail_once(_connection):
        """Fail the lookup once, then return data if it is retried."""
        calls.append(None)
        if len(calls) == 1:
            raise sqlite3.OperationalError("database is locked")
        return actual_list_types(connection)

    monkeypatch.setattr(garden.inventory, "list_types", fail_once)
    plant_group = client.tree.get_commands(guild=discord.Object(id=SERVER_ID))[
        0
    ]
    command = plant_group.get_command(command_name)
    interaction = FakeInteraction()

    try:
        asyncio.run(command.callback(interaction, argument))

        assert calls == [None]
        assert interaction.sent_messages == [
            "I couldn't read the inventory. Try again in a moment."
        ]
        assert "Peach" not in " ".join(interaction.sent_messages)
        assert interaction.sent_modals == []
    finally:
        connection.close()


def test_client_registers_plant_commands_for_configured_server(tmp_path):
    """Register the five slash commands in the selected server's tree."""
    client, connection = make_client(tmp_path)
    try:
        guild = discord.Object(id=SERVER_ID)
        groups = client.tree.get_commands(guild=guild)

        assert [group.name for group in groups] == ["plant"]
        assert {command.name for command in groups[0].commands} == {
            "add",
            "edit",
            "list",
            "remove",
            "water",
        }
        commands = {command.name: command for command in groups[0].commands}
        for command_name in ("add", "edit", "remove", "water"):
            assert commands[command_name].parameters[0].autocomplete is not None
        assert commands["water"].parameters[1].required is False
        assert client.intents.guilds is True
        assert client.intents.messages is False
    finally:
        connection.close()


def test_setup_hook_syncs_commands_only_to_the_configured_server(
    monkeypatch, tmp_path
):
    """Sync guild-scoped commands without requiring Discord credentials."""
    client, connection = make_client(tmp_path)
    synced_guilds = []

    async def record_sync(*, guild):
        synced_guilds.append(guild.id)
        return []

    monkeypatch.setattr(client.tree, "sync", record_sync)
    try:
        asyncio.run(client.setup_hook())
        assert synced_guilds == [SERVER_ID]
    finally:
        connection.close()


def test_add_and_edit_modals_have_guided_and_prefilled_fields(tmp_path):
    """Expose the approved form fields with existing values on edit."""
    client, connection = make_client(tmp_path)
    plant_type = garden.inventory.create_type(
        connection,
        "Peach trees",
        count=3,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )
    try:
        add_modal = garden.discord_app._AddTypeModal(
            client._flows,
            "Peach trees",
            SERVER_ID,
            CHANNEL_ID,
        )
        edit_modal = garden.discord_app._EditTypeModal(
            client._flows,
            plant_type,
            SERVER_ID,
            CHANNEL_ID,
        )

        assert add_modal.title == "Add plant type"
        assert [field.text for field in add_modal.children] == [
            "Plant count",
            "Water every (days)",
            "Last watered (YYYY-MM-DD)",
            "Frost sensitive? yes/no",
        ]
        assert edit_modal.title == "Edit plant type"
        assert [field.component.default for field in edit_modal.children] == [
            "Peach trees",
            "3",
            "7",
            "2026-12-16",
            "no",
        ]
    finally:
        connection.close()


def test_add_and_edit_modal_submissions_send_success_responses(tmp_path):
    """Submit both guided forms through the command flow and reply normally."""
    client, connection = make_client(tmp_path)
    add_modal = garden.discord_app._AddTypeModal(
        client._flows,
        "Peach trees",
        SERVER_ID,
        CHANNEL_ID,
    )
    add_modal.count._value = "2"
    add_modal.interval._value = "7"
    add_modal.last_watered._value = "2026-12-16"
    add_modal.frost_sensitive._value = "no"
    add_interaction = FakeInteraction()

    edit_interaction = FakeInteraction()
    try:
        asyncio.run(add_modal.on_submit(add_interaction))
        created = garden.inventory.list_types(connection)[0]
        edit_modal = garden.discord_app._EditTypeModal(
            client._flows,
            created,
            SERVER_ID,
            CHANNEL_ID,
        )
        edit_modal.name._value = "Peach trees"
        edit_modal.count._value = "4"
        edit_modal.interval._value = "9"
        edit_modal.last_watered._value = "2026-12-17"
        edit_modal.frost_sensitive._value = "yes"

        asyncio.run(edit_modal.on_submit(edit_interaction))

        assert add_interaction.sent_messages == [
            "Added Peach trees: 2 plants; water every 7 days; "
            "frost-sensitive: no; last watered: 2026-12-16."
        ]
        assert edit_interaction.sent_messages == [
            "Updated Peach trees: 4 plants; water every 9 days; "
            "frost-sensitive: yes; last watered: 2026-12-17."
        ]
    finally:
        connection.close()


def test_stale_edit_modal_does_not_overwrite_a_newer_watering_date(tmp_path):
    """Protect a watering update made while the edit form was open."""
    client, connection = make_client(tmp_path)
    created = garden.inventory.create_type(
        connection,
        "Peach",
        count=3,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )
    modal = garden.discord_app._EditTypeModal(
        client._flows,
        created,
        SERVER_ID,
        CHANNEL_ID,
    )
    modal.name._value = "Peach"
    modal.count._value = "4"
    modal.interval._value = "7"
    modal.last_watered._value = "2026-12-16"
    modal.frost_sensitive._value = "no"

    garden.inventory.water_type(
        connection,
        created.id,
        "2026-12-18",
        today=datetime.date(2026, 12, 19),
    )
    interaction = FakeInteraction()

    try:
        asyncio.run(modal.on_submit(interaction))

        assert (
            "changed since this form was opened" in interaction.sent_messages[0]
        )
        current = garden.inventory.get_type(connection, created.id)
        assert current.last_watered_at == datetime.date(2026, 12, 18)
    finally:
        connection.close()


def test_duplicate_add_is_rejected_before_opening_the_form(tmp_path):
    """Check the slash-command name before prompting for care details."""
    client, connection = make_client(tmp_path)
    garden.inventory.create_type(
        connection,
        "Peach trees",
        count=2,
        watering_interval_days=7,
        last_watered_at="2026-12-16",
        today=datetime.date(2026, 12, 19),
    )
    plant_group = client.tree.get_commands(guild=discord.Object(id=SERVER_ID))[
        0
    ]
    add_command = plant_group.get_command("add")
    interaction = FakeInteraction()

    try:
        asyncio.run(add_command.callback(interaction, "  PEACH TREES  "))

        assert interaction.sent_messages == [
            "A plant type with that name already exists. Choose another name."
        ]
        assert interaction.sent_modals == []
        assert len(garden.inventory.list_types(connection)) == 1

        unique_interaction = FakeInteraction()
        asyncio.run(add_command.callback(unique_interaction, "Rose"))
        assert unique_interaction.sent_messages == []
        assert len(unique_interaction.sent_modals) == 1
        assert isinstance(
            unique_interaction.sent_modals[0],
            garden.discord_app._AddTypeModal,
        )
    finally:
        connection.close()


def test_all_interaction_messages_disable_discord_mentions():
    """Pass explicit no-mentions policy to initial and followup messages."""
    calls = []

    class FakeResponse:
        """Capture the initial interaction response."""

        async def send_message(self, message, **kwargs):
            """Capture message and response keyword arguments."""
            calls.append((message, kwargs))

        def is_done(self):
            """Report that no initial response has been sent."""
            return False

    class FakeFollowup:
        """Capture followup messages."""

        async def send(self, message, **kwargs):
            """Capture followup message and response keyword arguments."""
            calls.append((message, kwargs))

    interaction = types.SimpleNamespace(
        response=FakeResponse(),
        followup=FakeFollowup(),
    )
    response = garden.command_flows.CommandResponse(
        messages=("@everyone", "Second message")
    )

    asyncio.run(garden.discord_app._send_response(interaction, response))

    assert [message for message, _ in calls] == [
        "@everyone",
        "Second message",
    ]
    for _, kwargs in calls:
        mentions = kwargs["allowed_mentions"]
        assert mentions.everyone is False
        assert mentions.users is False
        assert mentions.roles is False
        assert mentions.replied_user is False


def test_command_group_is_not_registered_globally(tmp_path):
    """Keep commands scoped to the configured server, not globally."""
    client, connection = make_client(tmp_path)
    try:
        assert client.tree.get_commands() == []
    finally:
        connection.close()
