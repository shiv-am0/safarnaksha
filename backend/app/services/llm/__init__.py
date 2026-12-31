"""LLM layer (D-010, D-022): Pydantic AI agents, model setup, prompts, costs and call logs.

Pydantic AI prints a banner and checks online for new versions once a day unless told not
to. A server shouldn't make surprise network calls or print banners, so both are switched
off here, before any agent runs (an explicit env var still wins).
"""

import os

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")
