"""Tests for generate_diagram tool in engine/tools.py."""

import json
import pytest


@pytest.mark.asyncio
async def test_generate_diagram():
    from haier_agent.engine.tools import generate_diagram

    # @tool returns an SdkMcpTool; call the underlying handler directly
    result = await generate_diagram.handler({
        "diagram_type": "flowchart",
        "definition": "graph TD; A-->B; B-->C;",
        "title": "Test Flow",
    })

    assert "content" in result
    text = result["content"][0]["text"]
    data = json.loads(text)

    assert data["_artifact"] == "mermaid"
    assert data["diagram_type"] == "flowchart"
    assert data["definition"] == "graph TD; A-->B; B-->C;"
    assert data["title"] == "Test Flow"


@pytest.mark.asyncio
async def test_generate_diagram_no_title():
    from haier_agent.engine.tools import generate_diagram

    result = await generate_diagram.handler({
        "diagram_type": "pie",
        "definition": "pie title test",
    })

    text = result["content"][0]["text"]
    data = json.loads(text)

    assert data["_artifact"] == "mermaid"
    assert data["diagram_type"] == "pie"
    assert data["title"] == ""


@pytest.mark.asyncio
async def test_generate_diagram_artifact_parseable_by_events():
    """Verify the tool output can be parsed as an artifact by the events pipeline."""
    from haier_agent.engine.tools import generate_diagram
    from haier_agent.engine.events import _try_extract_artifact

    result = await generate_diagram.handler({
        "diagram_type": "sequenceDiagram",
        "definition": "sequenceDiagram; A->>B: Hello",
        "title": "Sequence",
    })

    text = result["content"][0]["text"]
    artifact = _try_extract_artifact(text)

    assert artifact is not None
    assert artifact["type"] == "artifact"
    assert artifact["artifact_type"] == "mermaid"
    assert artifact["data"]["definition"] == "sequenceDiagram; A->>B: Hello"
    assert artifact["data"]["diagram_type"] == "sequenceDiagram"
    assert "_artifact" not in artifact["data"]
