
import json
import re
from typing import TypedDict, Any

from langgraph.graph import StateGraph, START, END

from app.prompts import PLANNER_PROMPT

from app.tools import (
    run_prompt,
    web_search,
    competitor_research,
    content_gap_analyzer,
    trend_idea_generator,
    caption_writer,
    hashtag_generator,
    reel_script_generator,
    title_thumbnail_generator,
    content_reviewer,
    content_revision,
    file_saver,
)

from app.memory import (
    save_generation,
    save_tool_events,
    save_evaluation,
    search_generations,
    get_preferences,
)

from app.schemas import TrendPilotOutput

# Shared information passed between graph nodes.
class TrendPilotState(TypedDict, total=False):
    topic: str
    platform: str
    tone: str
    audience: str
    output_types: list[str]
    research_enabled: bool
    test_mode: bool

    execution_plan: str
    selected_tools: list[str]

    research_results: dict
    research_context: str
    research_summary: str

    content_ideas: str
    selected_angle: str
    caption: str
    hashtags: str
    reel_script: str
    titles: str
    final_content: str

    review_result: str
    review_feedback: str
    review_score: float
    needs_revision: bool
    review_status: str
    revision_count: int
    max_revisions: int

    final_output: dict
    saved_file: str
    save_status: bool
    generation_id: int
    memory_context: str
    user_preferences: dict
    saved_files: list[str]

    tool_events: list[dict[str, str]]
    execution_status: str


def record_event(state: TrendPilotState, tool_name: str):
    """Append a tool execution record."""
    return state.get("tool_events", []) + [{
        "tool": tool_name,
        "status": "completed",
    }]

# NODE 0: Memory retrieval
def memory_node(state: TrendPilotState) -> dict:

    preferences = get_preferences()

    topic = state.get("topic", "").strip()

    previous_generations = (
        search_generations(topic, limit=3)
        if topic else []
    )

    memory_context = json.dumps({
        "saved_preferences": preferences,
        "previous_generations": previous_generations,
    }, ensure_ascii=False, indent=2)

    return {
        "platform": state.get("platform") or preferences.get(
            "default_platform", "LinkedIn"
        ),
        "tone": state.get("tone") or preferences.get(
            "default_tone", "Professional"
        ),
        "audience": state.get("audience") or preferences.get(
            "default_audience", "General audience"
        ),
        "user_preferences": preferences,
        "memory_context": memory_context,
        "tool_events": record_event(state, "memory_retrieval"),
    }

# NODE 1: Planning
def planner_node(state: TrendPilotState) -> dict:

    topic = state.get("topic", "").strip()

    if not topic:
        raise ValueError("A topic must be provided.")

    platform = state.get("platform", "LinkedIn")
    tone = state.get("tone", "Professional")
    audience = state.get("audience", "General audience")
    output_types = state.get(
        "output_types", ["post", "script", "titles"]
    )

    if state.get("test_mode", False):
        plan = (
            "1. Understand the topic and audience.\n"
            "2. Perform research if enabled.\n"
            "3. Generate the requested content.\n"
            "4. Review the generated content.\n"
            "5. Save the final result."
        )
    else:
        prompt = PLANNER_PROMPT.format(
            topic=topic,
            platform=platform,
            tone=tone,
            output_types=output_types,
            research_enabled=state.get("research_enabled", True),
        )

        plan = run_prompt(prompt, temperature=0.2)

    selected_tools = []

    if state.get("research_enabled", True):
        selected_tools.extend([
            "web_search",
            "competitor_research",
            "content_gap_analyzer",
        ])

    selected_tools.extend([
        "trend_idea_generator",
        "caption_writer",
        "hashtag_generator",
        "content_reviewer",
        "file_saver",
    ])

    return {
        "topic": topic,
        "platform": platform,
        "tone": tone,
        "audience": audience,
        "output_types": output_types,
        "execution_plan": plan,
        "selected_tools": selected_tools,
        "revision_count": 0,
        "max_revisions": state.get("max_revisions", 2),
        "tool_events": state.get("tool_events", []),
        "execution_status": "planning_completed",
    }


# NODE 2: Web research
def research_node(state: TrendPilotState) -> dict:

    topic = state["topic"]
    platform = state["platform"]

    search_results = web_search.invoke({
        "query": f"{topic} recent developments trends {platform}",
        "max_results": 5,
    })

    competitor_results = competitor_research.invoke({
        "topic": topic,
        "platform": platform,
        "max_results": 5,
    })

    research_results = {
        "web_search": search_results,
        "competitor_research": competitor_results,
    }

    events = state.get("tool_events", []) + [
        {"tool": "web_search", "status": "completed"},
        {"tool": "competitor_research", "status": "completed"},
    ]

    return {
        "research_results": research_results,
        "research_context": json.dumps(
            research_results,
            ensure_ascii=False,
            indent=2,
        ),
        "tool_events": events,
    }

# NODE 3: Research analysis
def analysis_node(state: TrendPilotState) -> dict:

    if state.get("test_mode", False):
        summary = "Research analysis skipped in CPU test mode."
        events = state.get("tool_events", [])

    else:
        summary = content_gap_analyzer.invoke({
            "topic": state["topic"],
            "platform": state["platform"],
            "search_results": state.get("research_context", ""),
        })

        events = record_event(state, "content_gap_analyzer")

    return {
        "research_summary": summary,
        "tool_events": events,
    }


# NODE 4: Content generation
def generation_node(state: TrendPilotState) -> dict:

    generation_context = "\n\n".join(filter(None, [
    state.get("research_summary", ""),
    state.get("memory_context", ""),
    ]))

    if state.get("test_mode", False):
        ideas = "[TEST] Example content ideas"
        angle = "[TEST] Educational content angle"
        caption = "[TEST] Example social media caption"
        hashtags = "#TrendPilot #AI"
        script = "[TEST] Example video script"
        titles = "[TEST] Example titles and thumbnail text"

    else:
        ideas = trend_idea_generator.invoke({
            "topic": state["topic"],
            "platform": state["platform"],
            "audience": state["audience"],
            "tone": state["tone"],
            "research_context": generation_context,
        })

        angle = state.get("selected_angle") or ideas

        output_types = [
            item.lower() for item in state["output_types"]
        ]

        caption = ""
        hashtags = ""
        script = ""
        titles = ""

        if "post" in output_types or "caption" in output_types:
            caption = caption_writer.invoke({
                "topic": state["topic"],
                "platform": state["platform"],
                "tone": state["tone"],
                "audience": state["audience"],
                "selected_angle": angle,
                "research_context": generation_context,
            })

            hashtags = hashtag_generator.invoke({
                "topic": state["topic"],
                "platform": state["platform"],
                "caption": caption,
            })

        if "script" in output_types or "reel" in output_types:
            script = reel_script_generator.invoke({
                "topic": state["topic"],
                "tone": state["tone"],
                "audience": state["audience"],
            })

        if any(
            item in output_types
            for item in ["titles", "title", "thumbnail"]
        ):
            titles = title_thumbnail_generator.invoke({
                "topic": state["topic"],
                "platform": state["platform"],
                "tone": state["tone"],
                "selected_angle": angle,
            })

    sections = [ 
        ("CONTENT IDEAS", ideas),
        ("CAPTION", caption),
        ("HASHTAGS", hashtags),
        ("VIDEO SCRIPT", script),
        ("TITLES AND THUMBNAILS", titles),
    ]

    final_content = "\n\n".join(
        f"## {heading}\n{content}"
        for heading, content in sections
        if content
    )

    events = state.get("tool_events", [])

    if not state.get("test_mode", False):
        events = record_event(state, "trend_idea_generator")

        if caption:
            events = record_event(
                {"tool_events": events}, "caption_writer"
            )
            events = record_event(
                {"tool_events": events}, "hashtag_generator"
            )

        if script:
            events = record_event(
                {"tool_events": events}, "reel_script_generator"
            )

        if titles:
            events = record_event(
                {"tool_events": events}, "title_thumbnail_generator"
            )

    return {
        "content_ideas": ideas,
        "selected_angle": angle,
        "caption": caption,
        "hashtags": hashtags,
        "reel_script": script,
        "titles": titles,
        "final_content": final_content,
        "tool_events": events,
    }


# NODE 5: Content review
def review_node(state: TrendPilotState) -> dict:

    if state.get("test_mode", False):
        review = (
            "DECISION: APPROVE\n"
            "SCORE: 10/10\n"
            "CPU test mode: review successfully simulated."
        )
        feedback = "No revision required."
        needs_revision = False
        score = 10.0

    else:
        review = content_reviewer.invoke({
            "content": state.get("final_content", ""),
            "platform": state["platform"],
            "tone": state["tone"],
        })

        match = re.search(
            r"SCORE:\s*(\d+(?:\.\d+)?)",
            review,
            re.IGNORECASE,
        )

        score = float(match.group(1)) if match else 0.0

        needs_revision = (
            "DECISION: APPROVE" not in review.upper()
        )

        feedback = review

    revision_count = state.get("revision_count", 0)

    if needs_revision and revision_count >= state.get(
        "max_revisions", 2
    ):
        status = "max_revisions_reached"
    elif needs_revision:
        status = "revision_required"
    else:
        status = "approved"

    events = state.get("tool_events", [])

    if not state.get("test_mode", False):
        events = record_event(state, "content_reviewer")

    return {
        "review_result": review,
        "review_feedback": feedback,
        "review_score": score,
        "needs_revision": needs_revision,
        "review_status": status,
        "tool_events": events,
    }


# NODE 6: Content revision
def revision_node(state: TrendPilotState) -> dict:

    revised_content = content_revision.invoke({
        "content": state.get("final_content", ""),
        "feedback": state.get("review_feedback", ""),
        "platform": state["platform"],
        "tone": state["tone"],
    })

    return {
        "final_content": revised_content,
        "revision_count": state.get("revision_count", 0) + 1,
        "tool_events": record_event(state, "content_revision"),
    }


# NODE 7: Save final result
def save_node(state: TrendPilotState) -> dict:

    final_output = {
        "topic": state["topic"],
        "platform": state["platform"],
        "tone": state["tone"],
        "audience": state["audience"],
        "research": state.get("research_results", {}),
        "research_summary": state.get("research_summary", ""),
        "content_ideas": state.get("content_ideas", ""),
        "caption": state.get("caption", ""),
        "hashtags": state.get("hashtags", ""),
        "reel_script": state.get("reel_script", ""),
        "titles": state.get("titles", ""),
        "final_content": state.get("final_content", ""),
        "review": state.get("review_result", ""),
        "review_score": state.get("review_score", 0),
        "review_status": state.get("review_status", ""),
        "revision_count": state.get("revision_count", 0),
        "execution_plan": state.get("execution_plan", ""),
    }

    final_output = TrendPilotOutput.model_validate(
        final_output
    ).model_dump(mode="json")

    saved_files = []

    # Save social media post
    post_content = "\n\n".join(filter(None, [
        state.get("caption", ""),
        state.get("hashtags", ""),
    ]))

    if post_content:
        saved_files.append(file_saver.invoke({
            "content": post_content,
            "filename": f"{state['topic']}_post",
            "file_format": "md",
            "output_type": "post",
        }))

    # Save video script
    if state.get("reel_script"):
        saved_files.append(file_saver.invoke({
            "content": state["reel_script"],
            "filename": f"{state['topic']}_script",
            "file_format": "md",
            "output_type": "script",
        }))

    # Save complete JSON package
    save_result = file_saver.invoke({
        "content": json.dumps(
            final_output,
            ensure_ascii=False,
            indent=4,
        ),
        "filename": f"{state['topic']}_trendpilot",
        "file_format": "json",
        "output_type": "package",
    })

    saved_files.append(save_result)

    events = state.get("tool_events", []) + [
        {"tool": "file_saver", "status": "completed"}
    ]

    generation_id = save_generation(final_output)

    save_tool_events(generation_id, events)

    save_evaluation(
        generation_id,
        state.get("review_score", 0),
        state.get("review_status", "unknown"),
        state.get("review_feedback", ""),
    )

    return {
        "final_output": final_output,
        "saved_file": save_result,
        "saved_files": saved_files,
        "save_status": True,
        "generation_id": generation_id,
        "tool_events": events,
        "execution_status": "completed",
    }

# Conditional routing after planning
def route_after_planning(state: TrendPilotState) -> str:
    if state.get("research_enabled", True):
        return "research"
    return "generate"


# Conditional routing after review
def route_after_review(state: TrendPilotState) -> str:
    if (
        state.get("needs_revision", False)
        and state.get("revision_count", 0)
        < state.get("max_revisions", 2)
    ):
        return "revise"

    return "save"


# Build and compile the graph
def build_trendpilot_graph():

    workflow = StateGraph(TrendPilotState)

    workflow.add_node("planner", planner_node)
    workflow.add_node("research", research_node)
    workflow.add_node("analysis", analysis_node)
    workflow.add_node("generate", generation_node)
    workflow.add_node("review", review_node)
    workflow.add_node("revise", revision_node)
    workflow.add_node("save", save_node)
    workflow.add_node("memory", memory_node)

    workflow.add_edge(START, "memory")
    workflow.add_edge("memory", "planner")

    workflow.add_conditional_edges(
        "planner",
        route_after_planning,
        {
            "research": "research",
            "generate": "generate",
        },
    )

    workflow.add_edge("research", "analysis")
    workflow.add_edge("analysis", "generate")
    workflow.add_edge("generate", "review")

    workflow.add_conditional_edges(
        "review",
        route_after_review,
        {
            "revise": "revise",
            "save": "save",
        },
    )

    workflow.add_edge("revise", "review")
    workflow.add_edge("save", END)

    return workflow.compile()


trendpilot_graph = build_trendpilot_graph()


def run_trendpilot(request: dict) -> dict:
    """Run the TrendPilot agent with a user request."""
    return trendpilot_graph.invoke(request)
