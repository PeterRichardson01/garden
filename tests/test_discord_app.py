"""Offline registration tests for the discord.py adapter."""

import asyncio
import datetime
import types

import discord

import garden.command_flows
import garden.config
import garden.discord_app
import garden.inventory
import garden.persistence

SERVER_ID = 123
CHANNEL_ID = 456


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


def test_all_interaction_messages_disable_discord_mentions():
    """Pass explicit no-mentions policy to initial and followup messages."""
    calls = []

    class FakeResponse:
        """Capture the initial interaction response."""

        async def send_message(self, message, **kwargs):
            calls.append((message, kwargs))

        def is_done(self):
            return False

    class FakeFollowup:
        """Capture followup messages."""

        async def send(self, message, **kwargs):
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
