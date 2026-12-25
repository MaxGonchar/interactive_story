class DomainError(Exception):
    """Base for all domain-rule violations."""

    http_status: int = 409
    error_code: str = "domain_error"
    message: str = "A domain rule was violated"


class SceneFinishedError(DomainError):
    """Operation rejected because the scene is already finished."""

    error_code = "scene_finished"
    message = "Scene is already finished"


class NotLastItemError(DomainError):
    """Deletion rejected because the item is not the last scene item."""

    error_code = "not_last_item"
    message = "Only the last item can be deleted"


class OpeningItemNotDeletableError(DomainError):
    """Deletion rejected because the item is the scene opening."""

    error_code = "opening_item_not_deletable"
    message = "The opening item cannot be deleted"


class ItemNotReplaceableError(DomainError):
    """Replace rejected because the item has no turn input (e.g. the opening)."""

    error_code = "not_replaceable"
    message = "This item cannot be replaced"


class NoAssistantMessageError(DomainError):
    """Regenerate rejected: last message is not from the assistant."""

    error_code = "no_assistant_message"
    message = "No assistant message to regenerate"


class NoUserMessageError(DomainError):
    """Regenerate rejected: no preceding user message found."""

    error_code = "no_user_message"
    message = "No preceding user message to regenerate from"


class NoStepsError(DomainError):
    """Choice operation rejected: story has no steps yet."""

    error_code = "no_steps"
    message = "Story has no steps yet"


class ActiveSceneExistsError(DomainError):
    """Scene creation rejected: story already has an active (unfinished) scene."""

    error_code = "active_scene_exists"
    message = "Story already has an active scene"


class NarratorModeNotSupportedError(DomainError):
    """Narrator mode is unavailable for this story type."""

    error_code = "narrator_mode_not_supported"
    message = "Narrator mode is only supported for scene stories"


class InvalidMessageAuthorError(DomainError):
    """Message author is not valid for the scene's participants."""

    http_status = 422
    error_code = "invalid_message_author"
    message = "Message author is not valid for this scene"

    def __init__(self, message: str = "Message author is not valid for this scene") -> None:
        self.message = message
        super().__init__(message)


class CharacterNotInSceneError(DomainError):
    """Character turn rejected because the character is not a scene participant."""

    http_status = 422
    error_code = "validation_error"
    message = "Character is not part of this scene"


class InvalidSceneParticipantsError(DomainError):
    """Scene participants do not satisfy character-driven play rules."""

    http_status = 422
    error_code = "validation_error"
    message = "Scene participants are invalid"

    def __init__(self, message: str = "Scene participants are invalid") -> None:
        self.message = message
        super().__init__(message)


class InvalidCharacterMemoryUpdatesError(DomainError):
    """Finish rejected because memory updates do not match scene participants."""

    http_status = 422
    error_code = "validation_error"
    message = "Memory updates must match the scene participants"


class CharacterNotParticipantError(DomainError):
    """Memory draft requested for a character that is not a scene participant."""

    error_code = "character_not_in_scene"
    message = "Character is not part of this scene"


class NotFoundError(DomainError):
    """Raised by repositories when a requested record does not exist."""

    http_status = 404
    error_code = "not_found"
    message = "Resource not found"

    def __init__(self, message: str = "Resource not found") -> None:
        self.message = message
        super().__init__(message)


class ModelRegistryError(DomainError):
    """Raised when the backend model registry is missing or invalid."""

    http_status = 500
    error_code = "internal_error"
    message = "Model registry configuration is invalid"


class CharacterConfigurationError(DomainError):
    """Raised when a character card or story character configuration is invalid."""

    http_status = 500
    error_code = "internal_error"
    message = "Character configuration is invalid"

    def __init__(self, message: str = "Character configuration is invalid") -> None:
        self.message = message
        super().__init__(message)


class InvalidModelError(DomainError):
    """Raised when a requested model is not in the backend registry."""

    http_status = 422
    error_code = "validation_error"
    message = "Requested model is not available"


class LLMError(Exception):
    """Raised when an LLM/upstream API call fails."""


class InvalidCharacterTurnError(LLMError):
    """Raised when structured character output has no public action or speech."""

    reason = "missing_action_and_speech"
