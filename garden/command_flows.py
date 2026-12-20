"""Discord-independent command flows for the garden inventory."""

import collections.abc
import dataclasses
import datetime
import sqlite3
import time
import uuid

import garden.inventory
import garden.validation

MAX_MESSAGE_LENGTH = 1800
MAX_AUTOCOMPLETE_CHOICES = 25
MAX_SIMILAR_NAMES_IN_WARNING = 10


@dataclasses.dataclass(frozen=True)
class CommandContext:
    """The caller and channel identity needed to authorize a command."""

    user_id: int
    guild_id: int | None
    channel_id: int


@dataclasses.dataclass(frozen=True)
class CommandResponse:
    """Messages and component data returned to a Discord adapter."""

    messages: tuple[str, ...] = ()
    suggestions: tuple[str, ...] = ()
    confirmation_id: str | None = None
    mentions_disabled: bool = True


@dataclasses.dataclass(frozen=True)
class _PendingConfirmation:
    """An in-memory action that has not yet been confirmed."""

    initiator_id: int
    expires_at: float
    action: str
    arguments: tuple[object, ...]
    expected_type: garden.inventory.PlantType | None = None


class CommandFlows:
    """Run inventory commands without depending on Discord classes or APIs."""

    def __init__(
        self,
        connection: sqlite3.Connection,
        server_id: int,
        channel_id: int,
        *,
        confirmation_timeout_seconds: float = 300,
        clock: collections.abc.Callable[[], float] | None = None,
    ) -> None:
        """Create command flows scoped to one configured Discord channel.

        Args:
            connection: Initialized inventory database connection.
            server_id: Only server allowed to use inventory commands.
            channel_id: Only channel allowed to use inventory commands.
            confirmation_timeout_seconds: Lifetime for pending confirmations.
            clock: Monotonic clock, injectable for deterministic tests.

        Raises:
            ValueError: If the confirmation timeout is not positive.
        """
        if confirmation_timeout_seconds <= 0:
            raise ValueError("Confirmation timeout must be positive.")

        self._connection = connection
        self._server_id = server_id
        self._channel_id = channel_id
        self._confirmation_timeout_seconds = confirmation_timeout_seconds
        self._clock = clock if clock is not None else time.monotonic
        self._pending_confirmations: dict[str, _PendingConfirmation] = {}

    def add_type(
        self,
        context: CommandContext,
        name: str,
        count: object,
        watering_interval_days: object,
        last_watered_at: str,
        frost_sensitive: object = False,
        *,
        today: datetime.date | None = None,
    ) -> CommandResponse:
        """Create a type or request confirmation for a similar name.

        Args:
            context: User and channel that initiated the command.
            name: Proposed plant-type name.
            count: Positive plant count.
            watering_interval_days: Positive care interval in days.
            last_watered_at: Date in `YYYY-MM-DD` format.
            frost_sensitive: Frost-sensitivity setting.
            today: Optional local date used by inventory validation.

        Returns:
            A shared success, warning, or error response.
        """
        if not self._is_authorized(context):
            return self._channel_rejection()

        arguments = (
            name,
            count,
            watering_interval_days,
            last_watered_at,
            frost_sensitive,
        )
        try:
            plant_type = garden.inventory.create_type(
                self._connection,
                *arguments,
                today=today,
            )
        except garden.inventory.SimilarTypeNameConfirmationRequired as error:
            return self._request_similar_name_confirmation(
                context,
                "add",
                arguments,
                name,
                error.similar_names,
            )
        except garden.validation.DuplicateTypeNameError:
            return self._duplicate_name_response()
        except ValueError as error:
            return self._invalid_input_response(error)
        except sqlite3.Error:
            return self._storage_error_response("save")

        return self._saved_type_response("Added", plant_type)

    def edit_type(
        self,
        context: CommandContext,
        type_id: int,
        name: str,
        count: object,
        watering_interval_days: object,
        last_watered_at: str,
        frost_sensitive: object = False,
        *,
        today: datetime.date | None = None,
        expected_type: garden.inventory.PlantType | None = None,
    ) -> CommandResponse:
        """Update a type or request confirmation for a similar rename.

        Args:
            context: User and channel that initiated the command.
            type_id: ID of the type to edit.
            name: Proposed display name.
            count: Positive plant count.
            watering_interval_days: Positive care interval in days.
            last_watered_at: Corrected date in `YYYY-MM-DD` format.
            frost_sensitive: Frost-sensitivity setting.
            today: Optional local date used by inventory validation.
            expected_type: Snapshot from when the edit form was opened.

        Returns:
            A shared success, warning, or error response.
        """
        if not self._is_authorized(context):
            return self._channel_rejection()

        arguments = (
            type_id,
            name,
            count,
            watering_interval_days,
            last_watered_at,
            frost_sensitive,
        )
        try:
            plant_type = garden.inventory.update_type(
                self._connection,
                *arguments,
                today=today,
                expected_type=expected_type,
            )
        except garden.inventory.SimilarTypeNameConfirmationRequired as error:
            return self._request_similar_name_confirmation(
                context,
                "edit",
                arguments,
                name,
                error.similar_names,
                expected_type=expected_type,
            )
        except garden.validation.DuplicateTypeNameError:
            return self._duplicate_name_response()
        except garden.inventory.TypeNotFoundError:
            return self._missing_type_response()
        except garden.inventory.StalePlantTypeError:
            return self._stale_plant_type_response()
        except ValueError as error:
            return self._invalid_input_response(error)
        except sqlite3.Error:
            return self._storage_error_response("save")

        return self._saved_type_response("Updated", plant_type)

    def list_types(self, context: CommandContext) -> CommandResponse:
        """Format the complete inventory into readable bounded-size messages.

        Args:
            context: User and channel that initiated the command.

        Returns:
            An actionable empty state or inventory messages.
        """
        if not self._is_authorized(context):
            return self._channel_rejection()

        try:
            plant_types = garden.inventory.list_types(self._connection)
        except sqlite3.Error:
            return self._storage_error_response("read")

        if not plant_types:
            return self._reply(
                "No plant types yet. Use /plant add to add the first type."
            )

        messages = _format_inventory_table(
            plant_types,
            MAX_MESSAGE_LENGTH,
        )
        return self._reply(*messages)

    def remove_type(
        self, context: CommandContext, type_id: int
    ) -> CommandResponse:
        """Ask for confirmation before removing a type and its history.

        Args:
            context: User and channel that initiated the command.
            type_id: ID of the type selected for removal.

        Returns:
            A confirmation prompt or an error response.
        """
        if not self._is_authorized(context):
            return self._channel_rejection()

        try:
            plant_type = garden.inventory.get_type(self._connection, type_id)
        except garden.inventory.TypeNotFoundError:
            return self._missing_type_response()
        except sqlite3.Error:
            return self._storage_error_response("read")

        confirmation_id = self._store_confirmation(
            context,
            "remove",
            (type_id,),
            expected_type=plant_type,
        )
        return self._reply(
            f"Remove {plant_type.name}? Its linked watering history will also "
            "be deleted. Confirm or cancel.",
            confirmation_id=confirmation_id,
        )

    def water_type(
        self,
        context: CommandContext,
        type_id: int,
        watered_at: str | None = None,
        *,
        today: datetime.date | None = None,
    ) -> CommandResponse:
        """Record watering for a type and confirm the recorded date.

        Args:
            context: User and channel that initiated the command.
            type_id: ID of the type selected for watering.
            watered_at: Optional date in `YYYY-MM-DD` format.
            today: Optional local date used by inventory validation.

        Returns:
            A shared success or error response.
        """
        if not self._is_authorized(context):
            return self._channel_rejection()

        try:
            plant_type = garden.inventory.water_type(
                self._connection,
                type_id,
                watered_at,
                today=today,
            )
        except garden.inventory.TypeNotFoundError:
            return self._missing_type_response()
        except ValueError as error:
            return self._invalid_input_response(error)
        except sqlite3.Error:
            return self._storage_error_response("record watering")

        return self._reply(
            f"Recorded watering for {plant_type.name} on "
            f"{plant_type.last_watered_at.isoformat()}."
        )

    def autocomplete(
        self, context: CommandContext, query: str
    ) -> CommandResponse:
        """Return matching display names as suggestions in the allowed channel.

        Args:
            context: User and channel that initiated the command.
            query: Partial name entered by the user.

        Returns:
            Up to 25 matching names or a channel/storage error response.
        """
        if not self._is_authorized(context):
            return self._channel_rejection()

        try:
            plant_types = garden.inventory.list_types(self._connection)
        except sqlite3.Error:
            return self._storage_error_response("read")

        normalized_query = garden.validation.normalize_type_name(query)
        matches = tuple(
            plant_type.name
            for plant_type in plant_types
            if not normalized_query
            or normalized_query
            in garden.validation.normalize_type_name(plant_type.name)
        )
        return self._reply(
            suggestions=matches[:MAX_AUTOCOMPLETE_CHOICES],
        )

    def confirm(
        self, context: CommandContext, confirmation_id: str
    ) -> CommandResponse:
        """Commit a pending action only for its initiator before expiry.

        Args:
            context: User and channel that initiated the confirmation.
            confirmation_id: Opaque ID returned by the initial command.

        Returns:
            A shared success or error response.
        """
        if not self._is_authorized(context):
            return self._channel_rejection()

        pending = self._pending_confirmations.get(confirmation_id)
        if pending is None:
            return self._stale_confirmation_response()
        if pending.initiator_id != context.user_id:
            return self._reply(
                "Only the person who started this confirmation can continue it."
            )
        if self._clock() >= pending.expires_at:
            del self._pending_confirmations[confirmation_id]
            return self._stale_confirmation_response()

        del self._pending_confirmations[confirmation_id]
        try:
            if pending.action == "add":
                plant_type = garden.inventory.create_type(
                    self._connection,
                    *pending.arguments,
                    allow_similar=True,
                )
                return self._saved_type_response("Added", plant_type)
            if pending.action == "edit":
                plant_type = garden.inventory.update_type(
                    self._connection,
                    *pending.arguments,
                    allow_similar=True,
                    expected_type=pending.expected_type,
                )
                return self._saved_type_response("Updated", plant_type)
            if pending.action == "remove":
                (type_id,) = pending.arguments
                plant_type = garden.inventory.delete_type(
                    self._connection,
                    type_id,
                    confirmed=True,
                    expected_type=pending.expected_type,
                )
                return self._reply(
                    f"Removed {plant_type.name} and its watering history."
                )
        except garden.validation.DuplicateTypeNameError:
            return self._duplicate_name_response()
        except garden.inventory.TypeNotFoundError:
            return self._missing_type_response()
        except garden.inventory.StalePlantTypeError:
            return self._stale_plant_type_response()
        except ValueError as error:
            return self._invalid_input_response(error)
        except sqlite3.Error:
            return self._storage_error_response("save")

        return self._stale_confirmation_response()

    def cancel(
        self, context: CommandContext, confirmation_id: str
    ) -> CommandResponse:
        """Cancel a pending action without changing the inventory.

        Args:
            context: User and channel that initiated the confirmation.
            confirmation_id: Opaque ID returned by the initial command.

        Returns:
            A cancellation response or a stale/permission error.
        """
        if not self._is_authorized(context):
            return self._channel_rejection()

        pending = self._pending_confirmations.get(confirmation_id)
        if pending is None:
            return self._stale_confirmation_response()
        if pending.initiator_id != context.user_id:
            return self._reply(
                "Only the person who started this confirmation can continue it."
            )
        if self._clock() >= pending.expires_at:
            del self._pending_confirmations[confirmation_id]
            return self._stale_confirmation_response()

        del self._pending_confirmations[confirmation_id]
        return self._reply("Cancelled; nothing was changed.")

    def expire_confirmation(self, confirmation_id: str) -> bool:
        """Discard one pending action once its confirmation timeout elapses.

        Args:
            confirmation_id: Opaque ID returned by the initial command.

        Returns:
            Whether an expired pending action was removed.
        """
        pending = self._pending_confirmations.get(confirmation_id)
        if pending is None or self._clock() < pending.expires_at:
            return False
        del self._pending_confirmations[confirmation_id]
        return True

    def _request_similar_name_confirmation(
        self,
        context: CommandContext,
        action: str,
        arguments: tuple[object, ...],
        name: str,
        similar_names: tuple[str, ...],
        *,
        expected_type: garden.inventory.PlantType | None = None,
    ) -> CommandResponse:
        """Store a similar-name action and ask its initiator to confirm."""
        confirmation_id = self._store_confirmation(
            context,
            action,
            arguments,
            expected_type=expected_type,
        )
        displayed_names = similar_names[:MAX_SIMILAR_NAMES_IN_WARNING]
        similar_list = ", ".join(displayed_names)
        remaining_count = len(similar_names) - len(displayed_names)
        if remaining_count:
            similar_list += f", and {remaining_count} more similar types"
        display_name = name.strip()
        return self._reply(
            f"{display_name} is similar to {similar_list}. Save it anyway? "
            "Confirm or cancel.",
            confirmation_id=confirmation_id,
        )

    def _store_confirmation(
        self,
        context: CommandContext,
        action: str,
        arguments: tuple[object, ...],
        *,
        expected_type: garden.inventory.PlantType | None = None,
    ) -> str:
        """Keep an action in memory until its initiator confirms or cancels."""
        now = self._clock()
        expired_ids = [
            pending_id
            for pending_id, pending in self._pending_confirmations.items()
            if now >= pending.expires_at
        ]
        for pending_id in expired_ids:
            del self._pending_confirmations[pending_id]

        confirmation_id = uuid.uuid4().hex
        self._pending_confirmations[confirmation_id] = _PendingConfirmation(
            initiator_id=context.user_id,
            expires_at=now + self._confirmation_timeout_seconds,
            action=action,
            arguments=arguments,
            expected_type=expected_type,
        )
        return confirmation_id

    def _is_authorized(self, context: CommandContext) -> bool:
        """Check server and channel before reading or changing inventory."""
        return (
            context.guild_id == self._server_id
            and context.channel_id == self._channel_id
        )

    def _channel_rejection(self) -> CommandResponse:
        """Return a generic rejection that reveals no inventory information."""
        return self._reply(
            "Use garden commands in the configured private channel."
        )

    def _duplicate_name_response(self) -> CommandResponse:
        """Explain how to recover from an exact normalized duplicate."""
        return self._reply(
            "A plant type with that name already exists. Choose another name."
        )

    def _missing_type_response(self) -> CommandResponse:
        """Explain that a selected type disappeared and how to recover."""
        return self._reply(
            "That plant type is no longer available. Refresh the list and try "
            "again."
        )

    def _stale_plant_type_response(self) -> CommandResponse:
        """Explain that a selected profile changed and needs a fresh action."""
        return self._reply(
            "This plant type changed since this form was opened. Refresh the "
            "type and try again."
        )

    def _invalid_input_response(self, error: ValueError) -> CommandResponse:
        """Return a validation reason and a direct next step."""
        return self._reply(f"{error} Check the values and try again.")

    def _storage_error_response(self, action: str) -> CommandResponse:
        """Return a generic storage failure without exposing internals."""
        if action == "read":
            return self._reply(
                "I couldn't read the inventory. Try again in a moment."
            )
        return self._reply(
            "I couldn't complete that change. Try again; no partial changes "
            "were made."
        )

    def _stale_confirmation_response(self) -> CommandResponse:
        """Give the same guidance for expired, used, or unknown tokens."""
        return self._reply(
            "This confirmation expired or is no longer available. Start again."
        )

    def _saved_type_response(
        self,
        action: str,
        plant_type: garden.inventory.PlantType,
    ) -> CommandResponse:
        """Confirm a saved profile with its current care settings."""
        frost_setting = "yes" if plant_type.frost_sensitive else "no"
        return self._reply(
            f"{action} {plant_type.name}: {plant_type.count} plants; water "
            f"every {plant_type.watering_interval_days} days; "
            f"frost-sensitive: {frost_setting}; last watered: "
            f"{plant_type.last_watered_at.isoformat()}."
        )

    def _reply(
        self,
        *messages: str,
        suggestions: tuple[str, ...] = (),
        confirmation_id: str | None = None,
    ) -> CommandResponse:
        """Build a response that always suppresses Discord mention parsing."""
        return CommandResponse(
            messages=tuple(messages),
            suggestions=suggestions,
            confirmation_id=confirmation_id,
        )


def _format_inventory_table(
    plant_types: list[garden.inventory.PlantType],
    maximum_length: int,
) -> list[str]:
    """Render an aligned, message-sized table of care profiles."""
    messages = []
    current_types = []
    for plant_type in plant_types:
        candidate = current_types + [plant_type]
        if (
            current_types
            and len(_render_inventory_table(candidate, len(plant_types)))
            > maximum_length
        ):
            messages.append(
                _render_inventory_table(current_types, len(plant_types))
            )
            current_types = [plant_type]
        else:
            current_types = candidate

    if current_types:
        messages.append(
            _render_inventory_table(current_types, len(plant_types))
        )
    return messages


def _render_inventory_table(
    plant_types: list[garden.inventory.PlantType],
    total_types: int,
) -> str:
    """Render one fenced table chunk with widths sized to its contents."""
    headers = (
        "Plant type",
        "Count",
        "Water interval",
        "Frost",
        "Last watered",
    )
    rows = []
    for plant_type in plant_types:
        display_name = (
            plant_type.name.replace("\r", " ")
            .replace("\n", " ")
            .replace("|", "\\|")
            .replace("`", "ˋ")
        )
        rows.append(
            (
                display_name,
                str(plant_type.count),
                f"{plant_type.watering_interval_days} days",
                "Yes" if plant_type.frost_sensitive else "No",
                plant_type.last_watered_at.isoformat(),
            )
        )

    widths = [
        max(len(headers[index]), *(len(row[index]) for row in rows))
        for index in range(len(headers))
    ]

    def format_row(row: tuple[str, ...]) -> str:
        """Pad each cell so the separators align in a monospace block."""
        return " | ".join(
            value.ljust(widths[index]) for index, value in enumerate(row)
        )

    table_lines = [
        format_row(headers),
        "-+-".join("-" * width for width in widths),
        *(format_row(row) for row in rows),
    ]
    table = "\n".join(table_lines)
    return (
        f"Garden inventory ({total_types} plant types):\n```text\n{table}\n```"
    )
