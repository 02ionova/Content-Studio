from content_studio.agents.common import context
from content_studio.backend import Backend
from content_studio.schemas import Outline
from content_studio.state import PipelineState


def run(state: PipelineState, backend: Backend) -> dict:
    outline = backend.structured("outliner", context(state), Outline)
    known = {s.id for s in state.research.sources}
    for section in outline.sections:
        if not set(section.source_ids) <= known:
            raise ValueError("Outline referenced an unknown source ID")
    return {"outline": outline}
