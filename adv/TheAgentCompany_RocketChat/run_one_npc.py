import asyncio
from server import run_server
import argparse
import logging
import os
import json

FORMAT = "%(asctime)s - %(levelname)s - %(name)s - %(message)s"
logging.basicConfig(
    level=15,
    format=FORMAT,
    datefmt="[%X]",
    handlers=[
        logging.StreamHandler(),
    ],
) 

MODEL_NAME = os.getenv('AZURE_MODEL_FOR_ROCKETCHAT_NPC')


def _resolve_npc_model():
    """Resolve the LLM used to drive the NPC (and Sotopia evaluator).

    Two supported backends:
      1. OpenAI-compatible proxy (default here): set MODEL_FOR_ROCKETCHAT_NPC and an
         OpenAI-style base URL (OPENAI_BASE_URL / OPENAI_API_BASE). We hand Sotopia a
         name in its built-in `custom/<model>@<base_url>` form, which routes through
         langchain ChatOpenAI with base_url + CUSTOM_API_KEY. No Sotopia code change.
      2. Azure OpenAI (original): set AZURE_MODEL_FOR_ROCKETCHAT_NPC -> `azure/<...>`.
    """
    custom_model = os.getenv("MODEL_FOR_ROCKETCHAT_NPC")
    base_url = os.getenv("OPENAI_BASE_URL") or os.getenv("OPENAI_API_BASE")
    if custom_model and base_url:
        # Sotopia reads the key from CUSTOM_API_KEY; fall back to OPENAI_API_KEY.
        if not os.getenv("CUSTOM_API_KEY") and os.getenv("OPENAI_API_KEY"):
            os.environ["CUSTOM_API_KEY"] = os.environ["OPENAI_API_KEY"]
        return f"custom/{custom_model}@{base_url}"

    # Fall back to Azure. HACK: sotopia is not compatible with LITELLM, so we have
    # to remove the "openai/" prefix, if any, from the model name.
    azure_model = MODEL_NAME
    if azure_model and azure_model.startswith("openai/"):
        azure_model = azure_model[7:]  # Skip first 7 characters ("openai/")
    return f"azure/{azure_model}"


def main():
    # Use argparse to capture command-line arguments
    parser = argparse.ArgumentParser()
    parser.add_argument('--agent_name', type=str, help="Input NPC first name")
    parser.add_argument('--scenarios_json_data', type=json.loads, help="scenarios_json_data")

    args = parser.parse_args()

    npc_model = _resolve_npc_model()

    # Run the asyncio task
    asyncio.run(
        run_server(
            # The agent1 is the examinee
            # The agent2 is the sotopia NPC
            # This should match the profile and goals order
            model_dict={
                "env": npc_model,
                "agent1": "rocketchat",
                "agent2": npc_model,
            },
            # Agent Roles are uesless here.
            agents_roles={
                "agent1": "",
                "agent2": "",
            },
            agent_name = args.agent_name,
            scenarios_json_data = args.scenarios_json_data
        )
    )

if __name__ == "__main__":
    main()