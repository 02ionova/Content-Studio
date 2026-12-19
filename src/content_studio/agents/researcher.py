from content_studio.backend import Backend
from content_studio.state import PipelineState


def run(state: PipelineState, backend: Backend) -> dict:
    corpus = backend.research(state.topic, state.target_audience)
    return {"research": corpus}
