
import json
import re
from pathlib import Path
from functools import lru_cache

import os
from tavily import TavilyClient
from langchain_core.tools import tool
from langchain_ollama import ChatOllama

from app.prompts import (
    TREND_IDEA_GENERATOR_PROMPT,
    CAPTION_WRITER_PROMPT,
    HASHTAG_GENERATOR_PROMPT,
    REEL_SCRIPT_GENERATOR_PROMPT,
    TITLE_THUMBNAIL_GENERATOR_PROMPT,
    CONTENT_REVIEWER_PROMPT,
    CONTENT_REVISION_PROMPT,
    WEB_SEARCH_QUERY_PROMPT,
    RESEARCH_ANALYSIS_PROMPT,
)


MODEL_NAME = "gemma3:4b"

@lru_cache(maxsize=2)
def get_llm(temperature: float = 0.7) -> ChatOllama:
    return ChatOllama(
        model=MODEL_NAME,
        temperature=temperature,
        num_predict=1024,
    )


def run_prompt(prompt: str, temperature: float = 0.7) -> str:
    try:
        response = get_llm(temperature).invoke(prompt)
        return str(response.content).strip()
    except Exception as exc:
        raise RuntimeError(
            f"Ollama generation failed: {exc}"
        ) from exc

@lru_cache(maxsize=1)
def get_tavily_client():
    api_key = os.environ.get("Tavily_API_Key")

    if not api_key:
        raise RuntimeError("Tavily_API_Key is not configured.")

    return TavilyClient(api_key=api_key)


def perform_web_search(
    query: str,
    max_results: int = 5,
    timelimit: str | None = None,
) -> str:
    """Perform a web search and return structured results."""

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    max_results = max(1, min(max_results, 10))

    time_ranges = {
        "d": "day",
        "w": "week",
        "m": "month",
        "y": "year",
    }

    try:
        search_params = {
            "query": query.strip(),
            "max_results": max_results,
        }

        if timelimit in time_ranges:
            search_params["time_range"] = time_ranges[timelimit]

        results = get_tavily_client().search(**search_params)

        cleaned_results = []

        for result in results.get("results", []):
            cleaned_results.append({
                "title": result.get("title", ""),
                "url": result.get("url", ""),
                "snippet": result.get("content", ""),
                "score": result.get("score"),
                "published_date": result.get("published_date"),
            })

        return json.dumps({
            "query": query,
            "results": cleaned_results,
        }, ensure_ascii=False, indent=2)

    except Exception as exc:
        return json.dumps({
            "query": query,
            "error": f"{type(exc).__name__}: {exc}",
            "results": [],
        }, ensure_ascii=False, indent=2)


@tool
def web_search(
    query: str,
    max_results: int = 5,
    timelimit: str | None = None,
) -> str:
    """Search the web for recent information, discussions and content trends.

    Args:
        query: Search terms or a research question.
        max_results: Number of results to return, between 1 and 10.
        timelimit: Optional time filter: d, w, m or y.
    """
    return perform_web_search(query, max_results, timelimit)


@tool
def competitor_research(
    topic: str,
    platform: str,
    max_results: int = 5,
) -> str:
    """Find publicly indexed competitors and existing content related to a topic.

    Args:
        topic: Topic or niche to investigate.
        platform: Social media platform being targeted.
        max_results: Maximum search results to retrieve.
    """
    query = (
        f"{topic} creators competitors existing content "
        f"{platform} content strategy"
    )
    return perform_web_search(query, max_results)


@tool
def trend_idea_generator(
    topic: str,
    platform: str,
    audience: str = "General audience",
    tone: str = "Engaging",
    research_context: str = "No research provided.",
) -> str:
    """Generate five creative content angles for a given topic and platform.

    Args:
        topic: Subject or project for content creation.
        platform: Target social media platform.
        audience: Intended target audience.
        tone: Desired writing style.
        research_context: Relevant findings from web research.
    """
    prompt = TREND_IDEA_GENERATOR_PROMPT.format(
        topic=topic,
        platform=platform,
        audience=audience,
        tone=tone,
        research_context=research_context,
    )
    return run_prompt(prompt)


@tool
def caption_writer(
    topic: str,
    platform: str,
    tone: str,
    audience: str,
    selected_angle: str,
    research_context: str = "No research provided.",
) -> str:
    """Write a polished social media caption for the selected content angle.

    Args:
        topic: Subject or project.
        platform: Target social media platform.
        tone: Desired writing style.
        audience: Intended target audience.
        selected_angle: Content angle selected by the agent or user.
        research_context: Relevant research findings.
    """
    prompt = CAPTION_WRITER_PROMPT.format(
        topic=topic,
        platform=platform,
        tone=tone,
        audience=audience,
        selected_angle=selected_angle,
        research_context=research_context,
    )
    return run_prompt(prompt)


@tool
def hashtag_generator(
    topic: str,
    platform: str,
    caption: str,
) -> str:
    """Generate relevant hashtags for a social media caption.

    Args:
        topic: Subject of the content.
        platform: Target social media platform.
        caption: Generated social media caption.
    """
    prompt = HASHTAG_GENERATOR_PROMPT.format(
        topic=topic,
        platform=platform,
        caption=caption,
    )
    return run_prompt(prompt, temperature=0.3)


@tool
def reel_script_generator(
    topic: str,
    tone: str,
    audience: str = "General audience",
) -> str:
    """Generate a 30-60 second short-form video script.

    Args:
        topic: Subject of the video.
        tone: Desired video style.
        audience: Intended audience.
    """
    prompt = REEL_SCRIPT_GENERATOR_PROMPT.format(
        topic=topic,
        tone=tone,
        audience=audience,
    )
    return run_prompt(prompt)


@tool
def title_thumbnail_generator(
    topic: str,
    platform: str,
    tone: str,
    selected_angle: str,
) -> str:
    """Generate catchy titles and short thumbnail text.

    Args:
        topic: Subject of the content.
        platform: Target platform.
        tone: Desired style.
        selected_angle: Selected content angle.
    """
    prompt = TITLE_THUMBNAIL_GENERATOR_PROMPT.format(
        topic=topic,
        platform=platform,
        tone=tone,
        selected_angle=selected_angle,
    )
    return run_prompt(prompt)


@tool
def content_gap_analyzer(
    topic: str,
    platform: str,
    search_results: str,
) -> str:
    """Analyze research results to identify competitors and content gaps.

    Args:
        topic: Topic or niche being investigated.
        platform: Target social media platform.
        search_results: Results gathered through web search.
    """
    prompt = RESEARCH_ANALYSIS_PROMPT.format(
        topic=topic,
        platform=platform,
        search_results=search_results,
    )
    return run_prompt(prompt, temperature=0.3)


@tool
def content_reviewer(
    content: str,
    platform: str,
    tone: str,
) -> str:
    """Review generated content and identify weaknesses and improvements.

    Args:
        content: Content that needs reviewing.
        platform: Intended social media platform.
        tone: Requested writing style.
    """
    prompt = CONTENT_REVIEWER_PROMPT.format(
        content=content,
        platform=platform,
        tone=tone,
    )
    return run_prompt(prompt, temperature=0.2)


@tool
def content_revision(
    content: str,
    feedback: str,
    platform: str,
    tone: str,
) -> str:
    """Revise content based on feedback from the content reviewer.

    Args:
        content: Original generated content.
        feedback: Reviewer's improvement suggestions.
        platform: Target social media platform.
        tone: Requested writing style.
    """
    prompt = CONTENT_REVISION_PROMPT.format(
        content=content,
        feedback=feedback,
        platform=platform,
        tone=tone,
    )
    return run_prompt(prompt)

@tool
def file_saver(
    content: str,
    filename: str,
    file_format: str = "md",
    output_type: str = "package",
) -> str:
    """Save generated posts, scripts or complete JSON packages.

    Args:
        content: Content to save.
        filename: Output filename.
        file_format: md, txt or json.
        output_type: post, script or package.
    """
    file_format = file_format.lower().lstrip(".")

    output_directories = {
        "post": "generated_posts",
        "script": "generated_scripts",
        "package": "saved_results",
    }

    if file_format not in ("md", "txt", "json"):
        raise ValueError("Supported formats: md, txt, json.")

    if output_type not in output_directories:
        raise ValueError("Invalid output type.")

    safe_name = re.sub(
        r"[^a-zA-Z0-9_-]+",
        "_",
        Path(filename).stem
    ).strip("_") or "trendpilot_result"

    if file_format == "json":
        content = json.dumps(
            json.loads(content),
            indent=4,
            ensure_ascii=False
        )

    output_dir = (
        Path(__file__).resolve().parents[1]
        / "outputs"
        / output_directories[output_type]
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"{safe_name}.{file_format}"
    output_path.write_text(content, encoding="utf-8")

    return f"File saved successfully: {output_path}"

TREND_PILOT_TOOLS = [
    web_search,
    competitor_research,
    trend_idea_generator,
    caption_writer,
    hashtag_generator,
    reel_script_generator,
    title_thumbnail_generator,
    content_gap_analyzer,
    content_reviewer,
    content_revision,
    file_saver,
]
