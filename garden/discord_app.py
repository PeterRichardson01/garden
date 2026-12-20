"""discord.py adapter for Garden command flows."""

import datetime
import sqlite3

import discord
import discord.app_commands

import garden.command_flows
import garden.config
import garden.inventory
import garden.validation


class _GardenClient(discord.Client):
    """Client that registers inventory commands for one configured server."""

    def __init__(
        self,
        config: garden.config.BotConfig,
        connection: sqlite3.Connection,
    ) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        super().__init__(intents=intents)
        self._guild = discord.Object(id=config.guild_id)
        self._guild_id = config.guild_id
        self._channel_id = config.channel_id
        self._database_connection = connection
        self._flows = garden.command_flows.CommandFlows(
            connection,
            config.guild_id,
            config.channel_id,
        )
        self.tree = discord.app_commands.CommandTree(self)
        self._register_commands()

    async def setup_hook(self) -> None:
        """Sync only this bot's commands to the configured server."""
        await self.tree.sync(guild=self._guild)

    def _register_commands(self) -> None:
        """Bind slash commands and autocomplete callbacks to command flows."""
        plant = discord.app_commands.Group(
            name="plant",
            description="Manage the shared garden inventory.",
        )

        @plant.command(
            name="add",
            description="Add a plant type and its shared care settings.",
        )
        async def add(
            interaction: discord.Interaction,
            name: str,
        ) -> None:
            context = _command_context(interaction)
            name_check = self._check_add_name(context, name)
            if name_check is not None:
                await _send_response(
                    interaction,
                    name_check,
                    ephemeral=not self._is_configured_channel(context),
                )
                return
            await interaction.response.send_modal(
                _AddTypeModal(
                    self._flows,
                    name,
                    self._guild_id,
                    self._channel_id,
                )
            )

        @add.autocomplete("name")
        async def autocomplete_add_name(
            interaction: discord.Interaction,
            current: str,
        ) -> list[discord.app_commands.Choice[str]]:
            response = self._flows.autocomplete(
                _command_context(interaction),
                current,
            )
            return _choices(response.suggestions)

        @plant.command(
            name="edit",
            description="Edit a plant type's shared care settings.",
        )
        async def edit(
            interaction: discord.Interaction,
            name: str,
        ) -> None:
            context = _command_context(interaction)
            if not self._is_configured_channel(context):
                await _send_response(
                    interaction,
                    self._flows.list_types(context),
                    ephemeral=True,
                )
                return

            try:
                plant_type = self._find_type_by_name(name)
            except sqlite3.Error:
                await _send_response(
                    interaction,
                    _read_error_response(),
                )
                return
            if plant_type is None:
                await _send_response(
                    interaction,
                    _response(
                        "That plant type is no longer available. "
                        "Refresh the list and try again."
                    ),
                )
                return
            await interaction.response.send_modal(
                _EditTypeModal(
                    self._flows,
                    plant_type,
                    self._guild_id,
                    self._channel_id,
                )
            )

        @edit.autocomplete("name")
        async def autocomplete_edit_name(
            interaction: discord.Interaction,
            current: str,
        ) -> list[discord.app_commands.Choice[str]]:
            response = self._flows.autocomplete(
                _command_context(interaction),
                current,
            )
            return _choices(response.suggestions)

        @plant.command(
            name="list",
            description="List plant types and their care settings.",
        )
        async def list_inventory(
            interaction: discord.Interaction,
        ) -> None:
            context = _command_context(interaction)
            await _send_response(
                interaction,
                self._flows.list_types(context),
                ephemeral=not self._is_configured_channel(context),
            )

        @plant.command(
            name="remove",
            description="Remove a plant type and its watering history.",
        )
        async def remove(
            interaction: discord.Interaction,
            name: str,
        ) -> None:
            context = _command_context(interaction)
            try:
                plant_type = self._find_type_if_authorized(context, name)
            except sqlite3.Error:
                await _send_response(
                    interaction,
                    _read_error_response(),
                    ephemeral=not self._is_configured_channel(context),
                )
                return
            if plant_type is None:
                response = self._flows.remove_type(context, -1)
            else:
                response = self._flows.remove_type(context, plant_type.id)
            await _send_flow_response(
                interaction,
                self._flows,
                response,
                context,
                ephemeral=not self._is_configured_channel(context),
            )

        @remove.autocomplete("name")
        async def autocomplete_remove_name(
            interaction: discord.Interaction,
            current: str,
        ) -> list[discord.app_commands.Choice[str]]:
            response = self._flows.autocomplete(
                _command_context(interaction),
                current,
            )
            return _choices(response.suggestions)

        @plant.command(
            name="water",
            description="Record when a plant type was watered.",
        )
        async def water(
            interaction: discord.Interaction,
            name: str,
            watered_at: str | None = None,
        ) -> None:
            context = _command_context(interaction)
            try:
                plant_type = self._find_type_if_authorized(context, name)
            except sqlite3.Error:
                await _send_response(
                    interaction,
                    _read_error_response(),
                    ephemeral=not self._is_configured_channel(context),
                )
                return
            type_id = plant_type.id if plant_type is not None else -1
            response = self._flows.water_type(
                context,
                type_id,
                watered_at,
            )
            await _send_flow_response(
                interaction,
                self._flows,
                response,
                context,
                ephemeral=not self._is_configured_channel(context),
            )

        @water.autocomplete("name")
        async def autocomplete_water_name(
            interaction: discord.Interaction,
            current: str,
        ) -> list[discord.app_commands.Choice[str]]:
            response = self._flows.autocomplete(
                _command_context(interaction),
                current,
            )
            return _choices(response.suggestions)

        self.tree.add_command(plant, guild=self._guild)

    def _find_type_if_authorized(
        self,
        context: garden.command_flows.CommandContext,
        name: str,
    ) -> garden.inventory.PlantType | None:
        """Resolve an exact normalized name only in the configured channel."""
        if not self._is_configured_channel(context):
            return None
        return self._find_type_by_name(name)

    def _find_type_by_name(
        self, name: str
    ) -> garden.inventory.PlantType | None:
        """Resolve an autocomplete name against the current inventory."""
        normalized_name = garden.validation.normalize_type_name(name)
        for plant_type in garden.inventory.list_types(
            self._database_connection
        ):
            if garden.validation.normalize_type_name(plant_type.name) == (
                normalized_name
            ):
                return plant_type
        return None

    def _check_add_name(
        self,
        context: garden.command_flows.CommandContext,
        name: str,
    ) -> garden.command_flows.CommandResponse | None:
        """Reject invalid or duplicate add names before opening the modal."""
        if not self._is_configured_channel(context):
            return self._flows.list_types(context)

        try:
            display_name = garden.validation.validate_type_name(name)
            existing_types = garden.inventory.list_types(
                self._database_connection
            )
            garden.validation.assert_unique_type_name(
                display_name,
                [
                    (plant_type.id, plant_type.name)
                    for plant_type in existing_types
                ],
            )
        except garden.validation.DuplicateTypeNameError:
            return _response(
                "A plant type with that name already exists. Choose another "
                "name."
            )
        except ValueError as error:
            return _response(f"{error} Check the name and try again.")
        except sqlite3.Error:
            return _read_error_response()
        return None

    def _is_configured_channel(
        self,
        context: garden.command_flows.CommandContext,
    ) -> bool:
        """Check the configured server and channel before adapter reads."""
        return _is_configured_channel(
            context,
            self._guild_id,
            self._channel_id,
        )


class _AddTypeModal(discord.ui.Modal):
    """Guided form for a new type's count and care settings."""

    def __init__(
        self,
        flows: garden.command_flows.CommandFlows,
        name: str,
        server_id: int,
        channel_id: int,
    ) -> None:
        super().__init__(title="Add plant type")
        self._flows = flows
        self._name = name
        self._server_id = server_id
        self._channel_id = channel_id
        self.count = discord.ui.TextInput(
            default="1",
            max_length=10,
        )
        self.interval = discord.ui.TextInput(
            default="7",
            max_length=10,
        )
        self.last_watered = discord.ui.TextInput(
            default=datetime.date.today().isoformat(),
            max_length=10,
        )
        self.frost_sensitive = discord.ui.TextInput(
            default="no",
            required=False,
            max_length=5,
        )
        self.add_item(
            discord.ui.Label(text="Plant count", component=self.count)
        )
        self.add_item(
            discord.ui.Label(
                text="Water every (days)",
                component=self.interval,
            )
        )
        self.add_item(
            discord.ui.Label(
                text="Last watered (YYYY-MM-DD)",
                component=self.last_watered,
            )
        )
        self.add_item(
            discord.ui.Label(
                text="Frost sensitive? yes/no",
                component=self.frost_sensitive,
            )
        )

    async def on_submit(self, interaction: discord.Interaction) -> None:
        """Validate the boolean field and submit the form to command logic."""
        frost_value = self.frost_sensitive.value.strip().casefold()
        if frost_value not in ("", "yes", "no"):
            await _send_response(
                interaction,
                _response("Frost sensitivity must be yes or no. Try again."),
            )
            return

        context = _command_context(interaction)
        response = self._flows.add_type(
            context,
            self._name,
            self.count.value,
            self.interval.value,
            self.last_watered.value,
            frost_value == "yes",
        )
        await _send_flow_response(
            interaction,
            self._flows,
            response,
            context,
            ephemeral=not _is_configured_channel(
                context,
                self._server_id,
                self._channel_id,
            ),
        )


class _EditTypeModal(discord.ui.Modal):
    """Prefilled form for editing a type's name and care settings."""

    def __init__(
        self,
        flows: garden.command_flows.CommandFlows,
        plant_type: garden.inventory.PlantType,
        server_id: int,
        channel_id: int,
    ) -> None:
        super().__init__(title="Edit plant type")
        self._flows = flows
        self._plant_type = plant_type
        self._type_id = plant_type.id
        self._server_id = server_id
        self._channel_id = channel_id
        self.name = discord.ui.TextInput(
            default=plant_type.name,
            max_length=100,
        )
        self.count = discord.ui.TextInput(
            default=str(plant_type.count),
            max_length=10,
        )
        self.interval = discord.ui.TextInput(
            default=str(plant_type.watering_interval_days),
            max_length=10,
        )
        self.last_watered = discord.ui.TextInput(
            default=plant_type.last_watered_at.isoformat(),
            max_length=10,
        )
        self.frost_sensitive = discord.ui.TextInput(
            default="yes" if plant_type.frost_sensitive else "no",
            max_length=5,
        )
        self.add_item(
            discord.ui.Label(text="Plant type name", component=self.name)
        )
        self.add_item(
            discord.ui.Label(text="Plant count", component=self.count)
        )
        self.add_item(
            discord.ui.Label(
                text="Water every (days)",
                component=self.interval,
            )
        )
        self.add_item(
            discord.ui.Label(
                text="Last watered (YYYY-MM-DD)",
                component=self.last_watered,
            )
        )
        self.add_item(
            discord.ui.Label(
                text="Frost sensitive? yes/no",
                component=self.frost_sensitive,
            )
        )

    async def on_submit(self, interaction: discord.Interaction) -> None:
        """Submit edited profile values to the command flow."""
        frost_value = self.frost_sensitive.value.strip().casefold()
        if frost_value not in ("yes", "no"):
            await _send_response(
                interaction,
                _response("Frost sensitivity must be yes or no. Try again."),
            )
            return

        context = _command_context(interaction)
        response = self._flows.edit_type(
            context,
            self._type_id,
            self.name.value,
            self.count.value,
            self.interval.value,
            self.last_watered.value,
            frost_value == "yes",
            expected_type=self._plant_type,
        )
        await _send_flow_response(
            interaction,
            self._flows,
            response,
            context,
            ephemeral=not _is_configured_channel(
                context,
                self._server_id,
                self._channel_id,
            ),
        )


class _ConfirmationView(discord.ui.View):
    """Initiator-only buttons for one pending command confirmation."""

    def __init__(
        self,
        flows: garden.command_flows.CommandFlows,
        context: garden.command_flows.CommandContext,
        confirmation_id: str,
    ) -> None:
        super().__init__(timeout=300)
        self._flows = flows
        self._initiator_id = context.user_id
        self._confirmation_id = confirmation_id
        self.message: discord.Message | None = None

    @discord.ui.button(label="Confirm", style=discord.ButtonStyle.primary)
    async def confirm(
        self,
        interaction: discord.Interaction,
        _button: discord.ui.Button,
    ) -> None:
        """Confirm the pending action through the Discord-independent flow."""
        context = _command_context(interaction)
        response = self._flows.confirm(context, self._confirmation_id)
        await self._answer_button(interaction, response)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(
        self,
        interaction: discord.Interaction,
        _button: discord.ui.Button,
    ) -> None:
        """Cancel the pending action without changing the inventory."""
        context = _command_context(interaction)
        response = self._flows.cancel(context, self._confirmation_id)
        await self._answer_button(interaction, response)

    async def on_timeout(self) -> None:
        """Disable expired controls without confirming their pending action."""
        self._flows.expire_confirmation(self._confirmation_id)
        if self.message is None:
            return
        for item in self.children:
            item.disabled = True
        try:
            await self.message.edit(view=self)
        except discord.HTTPException:
            return

    async def _answer_button(
        self,
        interaction: discord.Interaction,
        response: garden.command_flows.CommandResponse,
    ) -> None:
        """Keep the prompt available when another user tries its buttons."""
        if interaction.user.id != self._initiator_id:
            await interaction.response.send_message(
                "\n".join(response.messages),
                ephemeral=True,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return
        await interaction.response.edit_message(
            content="\n".join(response.messages),
            view=None,
            allowed_mentions=discord.AllowedMentions.none(),
        )


def create_bot(
    config: garden.config.BotConfig,
    connection: sqlite3.Connection,
) -> discord.Client:
    """Create a client with commands scoped to the configured server.

    Args:
        config: Validated Discord and database settings.
        connection: Initialized inventory database connection.

    Returns:
        A discord.py client ready to start.
    """
    return _GardenClient(config, connection)


def _command_context(
    interaction: discord.Interaction,
) -> garden.command_flows.CommandContext:
    """Extract caller and channel identity from an interaction."""
    return garden.command_flows.CommandContext(
        user_id=interaction.user.id,
        guild_id=interaction.guild_id,
        channel_id=interaction.channel_id,
    )


def _is_configured_channel(
    context: garden.command_flows.CommandContext,
    server_id: int,
    channel_id: int,
) -> bool:
    """Check the one configured server and private channel."""
    return context.guild_id == server_id and context.channel_id == channel_id


def _choices(names: tuple[str, ...]) -> list[discord.app_commands.Choice[str]]:
    """Convert command-flow suggestions to Discord autocomplete choices."""
    return [
        discord.app_commands.Choice(name=name, value=name) for name in names
    ]


def _response(message: str) -> garden.command_flows.CommandResponse:
    """Build a mention-safe response for adapter-only validation errors."""
    return garden.command_flows.CommandResponse(messages=(message,))


def _read_error_response() -> garden.command_flows.CommandResponse:
    """Return a retry response without attempting another database read."""
    return garden.command_flows.CommandResponse(
        messages=("I couldn't read the inventory. Try again in a moment.",)
    )


async def _send_flow_response(
    interaction: discord.Interaction,
    flows: garden.command_flows.CommandFlows,
    response: garden.command_flows.CommandResponse,
    context: garden.command_flows.CommandContext,
    *,
    ephemeral: bool = False,
) -> None:
    """Attach confirmation controls and keep allowed-channel replies shared."""
    view = None
    if response.confirmation_id is not None:
        view = _ConfirmationView(
            flows,
            context,
            response.confirmation_id,
        )
    if view is not None:
        view.message = await _send_response(
            interaction,
            response,
            ephemeral=ephemeral,
            view=view,
        )
        return
    await _send_response(
        interaction,
        response,
        ephemeral=ephemeral,
    )


async def _send_response(
    interaction: discord.Interaction,
    response: garden.command_flows.CommandResponse,
    *,
    ephemeral: bool = False,
    view: discord.ui.View | None = None,
) -> discord.Message | None:
    """Send all response messages with Discord mention parsing disabled."""
    view_message = None
    for index, message in enumerate(response.messages):
        if index == 0 and not interaction.response.is_done():
            await interaction.response.send_message(
                message,
                ephemeral=ephemeral,
                view=view,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            if view is not None:
                view_message = await interaction.original_response()
        else:
            sent_message = await interaction.followup.send(
                message,
                ephemeral=ephemeral,
                view=view if index == 0 else None,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            if view is not None and index == 0:
                view_message = sent_message
    return view_message
