from __future__ import annotations

import os

from fastapi import Depends

from app.llm.choice_engine_client import ChoiceEngineClient
from app.llm.character_agent_client import CharacterAgentClient
from app.llm.model_factory import CharacterDrivenModelFactory, make_character_driven_model_factory
from app.llm.narrator_client import NarratorClient
from app.llm.world_agent_client import WorldAgentClient
from app.llm.scene_llm_client import SceneLLMClient, SceneLLMClientFactory
from app.llm.story_engine_client import StoryEngineClient
from app.llm.venice_ai import VeniceAIChatModel
from app.repositories.character_driven_scene_repository import CharacterDrivenSceneRepository
from app.repositories.character_repository import CharacterRepository
from app.repositories.choice_driven_story_repository import ChoiceDrivenStoryRepository
from app.repositories.scene_repository import SceneRepository
from app.repositories.story_repository import StoryRepository
from app.repositories.llm_usage_repository import LLMUsageRepository
from app.repositories.model_registry_repository import ModelRegistryRepository
from app.services.character_driven_scene_creation_service import CharacterDrivenSceneCreationService
from app.services.character_driven_scene_finish_service import CharacterDrivenSceneFinishService
from app.services.character_driven_scene_item_service import CharacterDrivenSceneItemService
from app.services.character_driven_scene_query_service import CharacterDrivenSceneQueryService
from app.services.character_driven_scene_turn_service import (
    CharacterAgentClientFactory,
    CharacterDrivenSceneTurnService,
    NarratorClientFactory,
    WorldAgentClientFactory,
)
from app.llm.memory_agent_client import MemoryAgentClient
from app.services.character_driven_scene_memory_service import CharacterDrivenSceneMemoryService
from app.services.character_driven_scene_summary_service import CharacterDrivenSceneSummaryService
from app.services.choice_driven_play_service import ChoiceDrivenPlayService
from app.llm.summarize_llm_client import SummarizeLLMClient
from app.services.scene_creation_service import SceneCreationService
from app.services.scene_lifecycle_service import SceneLifecycleService
from app.services.scene_message_service import SceneMessageService
from app.services.scene_play_service import ScenePlayService
from app.services.scene_query_service import SceneQueryService
from app.services.scene_summarize_service import SceneSummarizeService
from app.services.story_query_service import StoryQueryService
from app.services.model_registry_service import ModelRegistryService

_DEFAULT_MODEL = "llama-3.3-70b"


def get_venice_model() -> VeniceAIChatModel:
    api_key = os.environ["VENICE_API_KEY"]
    model = os.environ.get("VENICE_MODEL", _DEFAULT_MODEL)
    return VeniceAIChatModel(model=model, api_key=api_key)


def get_summary_model() -> VeniceAIChatModel:
    api_key = os.environ["VENICE_API_KEY"]
    model = os.environ.get("SUMMARY_MODEL", _DEFAULT_MODEL)
    return VeniceAIChatModel(model=model, api_key=api_key)


def get_story_repository() -> StoryRepository:
    return StoryRepository()


def get_model_registry_repository() -> ModelRegistryRepository:
    return ModelRegistryRepository()


def get_model_registry_service(
    repo: ModelRegistryRepository = Depends(get_model_registry_repository),
) -> ModelRegistryService:
    return ModelRegistryService(repo)


def get_scene_repository() -> SceneRepository:
    return SceneRepository()


def get_llm_usage_repository() -> LLMUsageRepository:
    return LLMUsageRepository()


def get_character_repository() -> CharacterRepository:
    return CharacterRepository()


def get_scene_llm_client_factory() -> SceneLLMClientFactory:
    api_key = os.environ["VENICE_API_KEY"]

    def create_client(provider_model_id: str) -> SceneLLMClient:
        return SceneLLMClient(
            VeniceAIChatModel(model=provider_model_id, api_key=api_key)
        )

    return create_client


def get_character_driven_model_factory() -> CharacterDrivenModelFactory:
    api_key = os.environ["VENICE_API_KEY"]
    return make_character_driven_model_factory(api_key)


def get_scene_llm_client(
    model: VeniceAIChatModel = Depends(get_venice_model),
) -> SceneLLMClient:
    return SceneLLMClient(model)


def get_story_query_service(
    repo: StoryRepository = Depends(get_story_repository),
) -> StoryQueryService:
    return StoryQueryService(repo)


def get_scene_query_service(
    story_repo: StoryRepository = Depends(get_story_repository),
    scene_repo: SceneRepository = Depends(get_scene_repository),
) -> SceneQueryService:
    return SceneQueryService(story_repo, scene_repo)


def get_scene_play_service(
    scene_repo: SceneRepository = Depends(get_scene_repository),
    character_repo: CharacterRepository = Depends(get_character_repository),
    llm_client_factory: SceneLLMClientFactory = Depends(get_scene_llm_client_factory),
    model_registry_service: ModelRegistryService = Depends(get_model_registry_service),
    usage_repository: LLMUsageRepository = Depends(get_llm_usage_repository),
) -> ScenePlayService:
    return ScenePlayService(
        scene_repo,
        character_repo,
        llm_client_factory,
        model_registry_service,
        usage_repository,
    )


def get_scene_message_service(
    scene_repo: SceneRepository = Depends(get_scene_repository),
) -> SceneMessageService:
    return SceneMessageService(scene_repo)


def get_scene_lifecycle_service(
    scene_repo: SceneRepository = Depends(get_scene_repository),
) -> SceneLifecycleService:
    return SceneLifecycleService(scene_repo)


def get_scene_creation_service(
    story_repo: StoryRepository = Depends(get_story_repository),
    scene_repo: SceneRepository = Depends(get_scene_repository),
    model_registry_service: ModelRegistryService = Depends(get_model_registry_service),
) -> SceneCreationService:
    return SceneCreationService(story_repo, scene_repo, model_registry_service)


def get_character_driven_scene_repository(
    scene_repo: SceneRepository = Depends(get_scene_repository),
) -> CharacterDrivenSceneRepository:
    return CharacterDrivenSceneRepository(scene_repo)


def get_character_driven_scene_creation_service(
    story_repo: StoryRepository = Depends(get_story_repository),
    scene_repo: CharacterDrivenSceneRepository = Depends(get_character_driven_scene_repository),
    model_registry_service: ModelRegistryService = Depends(get_model_registry_service),
    character_repo: CharacterRepository = Depends(get_character_repository),
) -> CharacterDrivenSceneCreationService:
    return CharacterDrivenSceneCreationService(
        story_repo, scene_repo, model_registry_service, character_repo
    )


def get_character_driven_scene_finish_service(
    scene_repo: SceneRepository = Depends(get_scene_repository),
    character_repo: CharacterRepository = Depends(get_character_repository),
) -> CharacterDrivenSceneFinishService:
    return CharacterDrivenSceneFinishService(scene_repo, character_repo)


def get_character_driven_scene_query_service(
    story_repo: StoryRepository = Depends(get_story_repository),
    scene_repo: SceneRepository = Depends(get_scene_repository),
    character_driven_scene_repo: CharacterDrivenSceneRepository = Depends(
        get_character_driven_scene_repository
    ),
) -> CharacterDrivenSceneQueryService:
    return CharacterDrivenSceneQueryService(
        story_repo, scene_repo, character_driven_scene_repo
    )


def get_character_driven_scene_item_service(
    story_repo: StoryRepository = Depends(get_story_repository),
    scene_repo: SceneRepository = Depends(get_scene_repository),
    character_driven_scene_repo: CharacterDrivenSceneRepository = Depends(
        get_character_driven_scene_repository
    ),
) -> CharacterDrivenSceneItemService:
    return CharacterDrivenSceneItemService(
        story_repo, scene_repo, character_driven_scene_repo
    )


def get_narrator_client_factory(
    model_factory: CharacterDrivenModelFactory = Depends(get_character_driven_model_factory),
) -> NarratorClientFactory:
    def create_client(provider_model_id: str) -> NarratorClient:
        return NarratorClient(model_factory(provider_model_id))

    return create_client


def get_character_agent_client_factory(
    model_factory: CharacterDrivenModelFactory = Depends(get_character_driven_model_factory),
) -> CharacterAgentClientFactory:
    def create_client(provider_model_id: str) -> CharacterAgentClient:
        return CharacterAgentClient(model_factory(provider_model_id))

    return create_client


def get_world_agent_client_factory(
    model_factory: CharacterDrivenModelFactory = Depends(get_character_driven_model_factory),
) -> WorldAgentClientFactory:
    def create_client(provider_model_id: str) -> WorldAgentClient:
        return WorldAgentClient(model_factory(provider_model_id))

    return create_client


def get_character_driven_scene_turn_service(
    story_repo: StoryRepository = Depends(get_story_repository),
    scene_repo: SceneRepository = Depends(get_scene_repository),
    character_driven_scene_repo: CharacterDrivenSceneRepository = Depends(
        get_character_driven_scene_repository
    ),
    character_repo: CharacterRepository = Depends(get_character_repository),
    model_registry_service: ModelRegistryService = Depends(get_model_registry_service),
    usage_repository: LLMUsageRepository = Depends(get_llm_usage_repository),
    narrator_client_factory: NarratorClientFactory = Depends(get_narrator_client_factory),
    character_agent_client_factory: CharacterAgentClientFactory = Depends(
        get_character_agent_client_factory
    ),
    world_agent_client_factory: WorldAgentClientFactory = Depends(
        get_world_agent_client_factory
    ),
) -> CharacterDrivenSceneTurnService:
    return CharacterDrivenSceneTurnService(
        story_repo,
        scene_repo,
        character_driven_scene_repo,
        character_repo,
        model_registry_service,
        usage_repository,
        narrator_client_factory,
        character_agent_client_factory,
        world_agent_client_factory,
    )


def get_summarize_llm_client(
    model: VeniceAIChatModel = Depends(get_summary_model),
) -> SummarizeLLMClient:
    return SummarizeLLMClient(model)


def get_scene_summarize_service(
    scene_repo: SceneRepository = Depends(get_scene_repository),
    llm_client: SummarizeLLMClient = Depends(get_summarize_llm_client),
    usage_repository: LLMUsageRepository = Depends(get_llm_usage_repository),
) -> SceneSummarizeService:
    return SceneSummarizeService(scene_repo, llm_client, usage_repository)


def get_character_driven_scene_summary_service(
    story_repo: StoryRepository = Depends(get_story_repository),
    scene_repo: SceneRepository = Depends(get_scene_repository),
    character_driven_scene_repo: CharacterDrivenSceneRepository = Depends(
        get_character_driven_scene_repository
    ),
    llm_client: SummarizeLLMClient = Depends(get_summarize_llm_client),
    usage_repository: LLMUsageRepository = Depends(get_llm_usage_repository),
) -> CharacterDrivenSceneSummaryService:
    return CharacterDrivenSceneSummaryService(
        story_repo,
        scene_repo,
        character_driven_scene_repo,
        llm_client,
        usage_repository,
    )


def get_memory_agent_client(
    model: VeniceAIChatModel = Depends(get_summary_model),
) -> MemoryAgentClient:
    return MemoryAgentClient(model)


def get_character_driven_scene_memory_service(
    story_repo: StoryRepository = Depends(get_story_repository),
    scene_repo: SceneRepository = Depends(get_scene_repository),
    character_driven_scene_repo: CharacterDrivenSceneRepository = Depends(
        get_character_driven_scene_repository
    ),
    character_repo: CharacterRepository = Depends(get_character_repository),
    llm_client: MemoryAgentClient = Depends(get_memory_agent_client),
    usage_repository: LLMUsageRepository = Depends(get_llm_usage_repository),
) -> CharacterDrivenSceneMemoryService:
    return CharacterDrivenSceneMemoryService(
        story_repo,
        scene_repo,
        character_driven_scene_repo,
        character_repo,
        llm_client,
        usage_repository,
    )


def get_choice_driven_story_repository() -> ChoiceDrivenStoryRepository:
    return ChoiceDrivenStoryRepository()


def get_choice_engine_client(
    model: VeniceAIChatModel = Depends(get_venice_model),
) -> ChoiceEngineClient:
    return ChoiceEngineClient(model)


def get_story_engine_client(
    model: VeniceAIChatModel = Depends(get_venice_model),
) -> StoryEngineClient:
    return StoryEngineClient(model)


def get_choice_driven_play_service(
    repo: ChoiceDrivenStoryRepository = Depends(get_choice_driven_story_repository),
    character_repo: CharacterRepository = Depends(get_character_repository),
    choice_engine_client: ChoiceEngineClient = Depends(get_choice_engine_client),
    story_engine_client: StoryEngineClient = Depends(get_story_engine_client),
    usage_repository: LLMUsageRepository = Depends(get_llm_usage_repository),
) -> ChoiceDrivenPlayService:
    return ChoiceDrivenPlayService(
        repo=repo,
        character_repo=character_repo,
        choice_engine_client=choice_engine_client,
        story_engine_client=story_engine_client,
        usage_repository=usage_repository,
    )
