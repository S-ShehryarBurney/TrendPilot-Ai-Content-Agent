# TrendPilot — Agentic AI Content Intelligence & Creation

TrendPilot is an agentic AI application that helps users research a topic, identify competitor activity and content opportunities, and create platform-oriented social media content. It uses a LangGraph workflow to coordinate research, content generation, review, revision, and persistence.

The project was developed as part of the **AIRI Team PITB AI Internship — Task 2**.

## Table of Contents

- [Project Overview](#project-overview)
- [Features](#features)
- [Technology Stack](#technology-stack)
- [Architecture and Workflow](#architecture-and-workflow)
- [Agent Tools](#agent-tools)
- [Memory and Persistence](#memory-and-persistence)
- [Output Structure](#output-structure)
- [Project Structure](#project-structure)
- [Setup](#setup)
- [Running TrendPilot](#running-trendpilot)
- [Testing and Validation](#testing-and-validation)
- [Example Generation Topics](#example-generation-topics)
- [Known Limitations](#known-limitations)
- [Future Improvements](#future-improvements)

## Project Overview

Creating consistent, relevant content for different social platforms requires topic research, audience understanding, competitor awareness, writing, review, and organisation of the final assets. TrendPilot brings these activities together in one workflow.

A user provides a topic and content requirements such as platform, tone, audience, and desired output formats. The agent can retrieve web research, inspect competitor-related results, analyse content gaps, generate content, review it, revise it when required, and save the resulting assets. SQLite stores generation history, tool activity, evaluations, and user preferences so that previous work can be retrieved in later runs.

TrendPilot runs through a Rich-powered command-line interface (CLI). The language model is served locally through Ollama using Gemma 3:4B. Tavily provides web search.

## Features

- **Research-assisted content creation:** Search the web for topic-related information using Tavily.
- **Competitor research:** Retrieve search results related to tools, brands, creators, or competitors in a selected topic and platform context.
- **Content-gap analysis:** Analyse research material to identify potential opportunities and gaps.
- **Content ideation:** Generate content ideas and possible angles for a topic.
- **Platform-oriented writing:** Generate captions, hashtags, short-form video scripts, and title/thumbnail suggestions according to the requested output types.
- **Content review and revision:** Review generated content and route it for revision when the review does not approve it, subject to the configured revision limit.
- **Persistent memory:** Store and retrieve previous generations and saved preferences using SQLite.
- **Structured output:** Validate the final content package with a Pydantic model before persistence.
- **Organised file output:** Save post content, video scripts, and complete JSON packages in separate directories.
- **Interactive CLI:** Provide content creation, generation history, saved preferences, and exit options in a terminal interface.
- **Demo and live modes:** Demo mode supports workflow/interface testing without model inference; live mode uses the Ollama model.

## Technology Stack

| Technology | Role |
|---|---|
| Python | Application and workflow implementation |
| Ollama | Local model serving |
| Gemma 3:4B | Language model used for planning and content-related generation/review |
| LangChain | Model and tool integrations |
| LangGraph | Stateful agent workflow, nodes, and conditional routing |
| Tavily API | Web search and research retrieval |
| SQLite (`sqlite3`) | Persistent storage for generations, tool logs, evaluations, and preferences |
| Pydantic | Final-output schema validation |
| Rich | Formatted terminal interface, tables, panels, prompts, and progress indicators |

SQLite is accessed through Python's standard-library `sqlite3` module; a separate SQLite Python package is not required.

## Architecture and Workflow

TrendPilot separates the application into prompt definitions, tools, workflow orchestration, memory, output schemas, and the CLI.

### Workflow

1. **Memory retrieval:** Load saved user preferences and search for a small number of previous generations related to the requested topic.
2. **Planning:** Validate the topic, apply defaults where request preferences are not supplied, and create an execution plan.
3. **Conditional research:** If research is enabled, run web search and competitor research, then analyse the retrieved material. If research is disabled, proceed directly to generation.
4. **Content generation:** Generate ideas and the requested content formats.
5. **Review:** Evaluate the generated content and determine whether it is approved or needs revision.
6. **Revision loop:** If revision is required and the configured revision limit has not been reached, revise the content and send it through review again.
7. **Validation and saving:** Validate the final output with the Pydantic schema, save the individual content assets and JSON package, and record generation, tool, and evaluation information in SQLite.

### LangGraph workflow diagram

```mermaid
flowchart TD
    A([Start]) --> B[Memory retrieval]
    B --> C[Planner]
    C --> D{Research enabled?}
    D -- Yes --> E[Web search and competitor research]
    E --> F[Research / content-gap analysis]
    F --> G[Content generation]
    D -- No --> G
    G --> H[Content review]
    H --> I{Approved or revision limit reached?}
    I -- Revision required --> J[Content revision]
    J --> H
    I -- Approved / limit reached --> K[Pydantic validation and save]
    K --> L[(SQLite persistence)]
    K --> M[(Output files)]
    L --> N([End])
    M --> N
```

The workflow supports a research-enabled path and a research-disabled path. The review node can route content through a revision loop up to the configured maximum number of revisions.

## Agent Tools

The application registers the following 11 tools in `app/tools.py`:

| Tool | Purpose |
|---|---|
| `web_search` | Retrieve web results for a supplied query using Tavily. |
| `competitor_research` | Search for competitor- and platform-related information. |
| `content_gap_analyzer` | Analyse research material for content gaps and opportunities. |
| `trend_idea_generator` | Generate content ideas and angles for the requested topic. |
| `caption_writer` | Write a platform-oriented caption or post draft. |
| `hashtag_generator` | Suggest hashtags related to the topic and generated caption. |
| `reel_script_generator` | Generate a short-form video or reel script. |
| `title_thumbnail_generator` | Suggest titles and thumbnail text. |
| `content_reviewer` | Evaluate generated content and return review feedback. |
| `content_revision` | Revise content using the review feedback. |
| `file_saver` | Save post, script, or complete package files to the designated output directory. |

The agent orchestrates these tools through LangGraph nodes. Research and content tools are invoked according to the selected workflow and requested output types.

## Memory and Persistence

TrendPilot uses a SQLite database stored at `data/trendpilot.db`. The database is initialised by `app/memory.py` and contains four tables:

| Table | Stored information |
|---|---|
| `generation_history` | Request details and the complete structured output for each saved generation. |
| `tool_execution_logs` | Tool names, execution statuses, and associated details for a generation. |
| `evaluation_logs` | Review score, review status, and feedback for a generation. |
| `user_preferences` | Key/value preferences such as the default platform. |

The memory node retrieves saved preferences and searches previous generations by topic. Explicit values supplied in a new request take precedence; saved preferences provide defaults when values are omitted. Retrieved memory context is passed to the idea-generation and caption-generation calls.

The application also saves a complete JSON package for each completed run. SQLite persistence and file persistence serve different purposes: the database supports history and retrieval, while the output files provide portable content artifacts.

## Output Structure

Generated assets are routed into the following directories:

| Directory | Contents |
|---|---|
| `outputs/generated_posts/` | Markdown files containing generated social posts or captions, including associated hashtags when available. |
| `outputs/generated_scripts/` | Markdown files containing generated short-form video scripts. |
| `outputs/saved_results/` | Complete JSON packages containing request details, research data, generated content, review information, and execution metadata. |

A single run may create more than one file. For example, a request for a post and a script can produce a post file, a script file, and one complete JSON package.

## Project Structure

The main project layout is:

```text
Agentic_AI_Task_2/
├── app/
│   ├── agent.py
│   ├── cli.py
│   ├── memory.py
│   ├── prompts.py
│   ├── schemas.py
│   └── tools.py
├── data/
│   └── trendpilot.db
├── outputs/
│   ├── generated_posts/
│   ├── generated_scripts/
│   └── saved_results/
├── screenshots/
├── README.md
└── requirements.txt
```

The Colab notebook is maintained separately in Google Drive's `Colab Notebooks` folder. The `screenshots/` folder will contain the final submission evidence. The SQLite database tables are created by running init_db() during notebook setup.

## Setup

### Prerequisites

- Python 3.11 or later (the development and validation environment used Google Colab with Python 3.13).
- Ollama installed and running.
- Gemma 3:4B available in Ollama for live generation.
- A Tavily API key for web research.
- Google Colab and Google Drive if following the notebook-based setup used during development.

### Install Python dependencies

Install the dependencies in the project environment:

```bash
pip install -r requirements.txt
```

The application uses the following primary Python packages:

```text
langgraph
langchain-core
langchain-ollama
tavily-python
pydantic
rich>=12.4.4,<14
```

The `rich` version is constrained below 14 to avoid a dependency conflict observed in the Google Colab environment with the preinstalled `bigframes` package. Add any additional packages required by the final source imports to `requirements.txt` before creating a fresh environment.

### Configure Ollama and Gemma

Install Ollama for your operating system, start the Ollama service, and download the model:

```bash
ollama pull gemma3:4b
```

Confirm that the model is available:

```bash
ollama list
```

Live execution requires the Ollama service to be running and the model to be available. Model inference speed depends on the available hardware. A compatible GPU can improve inference performance; CPU-only execution may be significantly slower.

### Configure Tavily

Create a Tavily API key and configure it as an environment variable named `Tavily_API_Key`.

In the Google Colab workflow, the key is stored in Colab Secrets using the exact secret name:

```text
Tavily_API_Key
```

Load it into the environment without hardcoding the secret in source code:

```python
import os
from google.colab import userdata

os.environ["Tavily_API_Key"] = userdata.get("Tavily_API_Key")
```

Do not commit API keys, secret files, or credentials to the repository.

## Running TrendPilot

### Using the Google Colab notebook

1. Open `Agentic_AI_Task_2.ipynb` in Google Colab.
2. Mount Google Drive and set the project directory.
3. Install the required dependencies.
4. Start or connect to the Ollama service and ensure `gemma3:4b` is available for live inference.
5. Load the Tavily secret if research will be used.
6. Run the application setup cells and import the CLI.
7. Launch the CLI:

```python
from app.cli import main
main()
```

### Running the CLI from a configured Python environment

From the project root, run:

```bash
python -m app.cli
```

Ensure the project root is on `PYTHONPATH` or run the command from the project root so that the `app` package can be imported.

### CLI options

The CLI provides the following main-menu options:

1. **Create Content** — enter a topic, platform, tone, audience, and requested output types; choose demo or live mode; optionally enable web and competitor research.
2. **View Generation History** — view recent generations stored in SQLite.
3. **View Saved Preferences** — view preferences stored in SQLite.
4. **Exit** — close the CLI.

### Demo mode and live mode

- **Demo mode** is intended for interface and workflow testing. It simulates content generation and review; it does not produce genuine Gemma-generated content.
- **Live mode** invokes the configured Ollama model for planning and content-generation/review tasks. It requires the Ollama service and Gemma 3:4B to be available.

When research is enabled, the application also uses Tavily. Tavily searches may consume API quota. When research is disabled, the workflow skips the research branch and proceeds to content generation.

## Testing and Validation

During development, the following tests were executed:

| Test | Purpose | Recorded outcome |
|---|---|---|
| Live generation 1 | LinkedIn post about how small businesses can use AI to reduce repetitive work. | Generated and saved. |
| Live generation 2 | Instagram caption about sustainable fashion choices for Gen Z. | Generated and saved. |
| Live generation 3 | YouTube short-form script about practical cybersecurity habits for remote workers. | Generated and saved. |
| Live generation 4 | Research-backed LinkedIn content about AI tools for independent content creators. | Generated and saved. |
| Live generation 5 | Multi-format LinkedIn content about personal branding mistakes for new professionals. | Generated and saved. |
| Memory retrieval | Retrieve previous topic-related generations and saved preferences. | Passed. |
| Research routing | Execute the research-enabled branch and retrieve web and competitor results. | Passed; five results were returned for each tested research tool. |
| Structured output | Validate the final package with the Pydantic schema and save the JSON output. | Passed. |
| Persistence | Save and retrieve generation history, tool logs, evaluation records, and preferences. | Passed. |
| Empty-topic validation | Reject a request with an empty topic. | Passed with `A topic must be provided.` |

Research was enabled for all five live generation runs. The five topics were saved as complete JSON packages in `outputs/saved_results/`. Post/caption and script assets were routed to their respective output folders according to the requested format.

Demo-mode runs were used separately to test workflow execution and should not be counted as genuine AI-generated outputs. The tests above record the observed functional outcomes; they are not benchmark or accuracy measurements.

## Example Generation Topics

The following topics were used for the five live generation runs:

1. **How Small Businesses Can Use AI to Reduce Repetitive Work** — LinkedIn post.
2. **Sustainable Fashion Choices for Gen Z** — Instagram caption and hashtags.
3. **Five Practical Cybersecurity Habits for Remote Workers** — YouTube short-form video script.
4. **AI Tools for Independent Content Creators** — research-backed LinkedIn post.
5. **Personal Branding Mistakes New Professionals Should Avoid** — LinkedIn post, script, and title suggestions.

## Known Limitations

- Live model execution depends on a functioning Ollama service and an available Gemma 3:4B model. In constrained CPU environments, inference may be slow or time out.
- Research quality and freshness depend on Tavily search results and the availability of source material. Search results may not include publication dates.
- Competitor research is based on retrieved web information; it does not imply direct access to private competitor analytics or platform accounts.
- Demo mode simulates content generation and review and is not a substitute for live model validation.
- The application currently provides a CLI rather than a hosted web interface.
- Model output quality should be checked by users before publication. Generated claims and research findings may require independent verification.

## Future Improvements

Potential future improvements include:

- More robust structured model responses and stricter validation of review decisions.
- Better handling of missing dates, low-quality sources, and contradictory research results.
- More detailed analytics and test reporting.
- Additional platform-specific formatting and output templates.
- A hosted interface or API in addition to the CLI.
- Expanded memory retrieval and relevance ranking for larger generation histories.
- Automated regression tests for the workflow and tools.

---

**Project:** TrendPilot  
**Programme:** AIRI Team PITB AI Internship — Task 2  
**Primary interface:** Rich-powered Python CLI  
**Model:** Gemma 3:4B via Ollama
