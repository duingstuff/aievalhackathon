
import os
import re
import requests
import json
import sys
from datetime import datetime
from typing import List, Dict, Any, Optional

# Add the parent directory to sys.path to allow imports from src
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

try:
    from agents import Runner, Agent
    from agents.sessions.in_memory_session_service import InMemorySessionService
    from agents.artifacts.in_memory_artifact_service import InMemoryArtifactService
except ImportError:
    print("Warning: 'agents' library not found. Using mock implementation.")
    from src.mock_agents import Runner, Agent, InMemorySessionService, InMemoryArtifactService

import google.generativeai as genai
from google.generativeai import GenerativeModel, GenerationConfig
from google.generativeai.protos import Part, Content

# --- Utility Functions ---

def extract_responses_from_code(agent_code: str) -> list:
    """
    Extracts sample responses from the agent's code (Simplified Placeholder).
    """
    matches = re.findall(r"text=['\"](.*?)['\"]", agent_code, re.DOTALL)
    return matches

def parse_evaluation(evaluation_text: str) -> dict:
    """Parses the evaluation text from the Gemini model."""
    scores = {}
    try:
        scores = json.loads(evaluation_text)
    except json.JSONDecodeError:
        match = re.search(r"fluency:\s*(\d+).*coherence:\s*(\d+).*relevance:\s*(\d+).*helpfulness:\s*(\d+)", evaluation_text, re.IGNORECASE)
        if match:
            scores = {
                "fluency": int(match.group(1)),
                "coherence": int(match.group(2)),
                "relevance": int(match.group(3)),
                "helpfulness": int(match.group(4)),
            }
    return scores

def google_search(query: str) -> dict:
    """Performs a Google Search (using the Custom Search JSON API)."""
    api_key = os.environ.get('GOOGLE_SEARCH_API_KEY')
    cx = os.environ.get('SEARCH_ENGINE_ID')

    if not api_key or not cx:
        print("Missing GOOGLE_SEARCH_API_KEY or SEARCH_ENGINE_ID environment variables.")
        return {}

    try:
        url = f"https://www.googleapis.com/customsearch/v1?key={api_key}&cx={cx}&q={query}"
        response = requests.get(url)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error during Google Search: {e}")
        return {}

def extract_claims(text: str) -> list:
    """Extracts factual claims from the agent's response (Placeholder)."""
    sentences = re.split(r'(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=\.|\?)\s', text)
    return sentences

def verify_claim(claim: str, search_results: dict) -> bool:
    """Verifies a claim against search results (Placeholder)."""
    if not search_results or 'items' not in search_results:
        return False

    for item in search_results['items']:
        if claim.lower() in item.get('title', '').lower() or claim.lower() in item.get('snippet', '').lower():
            return True
    return False

# --- Tool Definitions ---

def generation_evaluator(agent_code: str, sample_interactions: list = None) -> dict:
    """Evaluates the generation quality of the agent's responses."""
    try:
        model = GenerativeModel("gemini-1.5-pro-002")
    except Exception:
        print("Warning: Could not initialize GenerativeModel. Check API keys.")
        return {}

    if sample_interactions is None:
        sample_responses = extract_responses_from_code(agent_code)
    else:
        sample_responses = [interaction['output'] for interaction in sample_interactions]

    scores = {}
    for i, response in enumerate(sample_responses):
        prompt = f"""Evaluate the following response based on fluency, coherence, relevance, and helpfulness.  Provide a score from 0 to 10 for each, where 10 is best.

        Response:
        {response}

        Scores (in JSON format):
        """
        try:
            evaluation = model.generate_content(prompt)
            scores[f"response_{i}"] = parse_evaluation(evaluation.text)
        except Exception as e:
             print(f"Error during generation evaluation: {e}")
             scores[f"response_{i}"] =  {"fluency": 0, "coherence": 0, "relevance": 0, "helpfulness": 0}
    return scores

def context_evaluator(agent_code: str, sample_interactions: list) -> float:
    """Evaluates the agent's ability to maintain and use context."""
    if not sample_interactions:
         return 0.0

    try:
        model = GenerativeModel("gemini-1.5-pro-002")
    except Exception:
        return 0.0

    conversation_history = ""
    total_context_score = 0

    for interaction in sample_interactions:
        user_input = interaction['input']
        agent_response = interaction['output']

        prompt = f"""
        You are evaluating an AI agent's ability to maintain context in a conversation.
        Here is the conversation history so far:
        {conversation_history}

        The user's latest input is:
        {user_input}

        The agent's response is:
        {agent_response}

        Rate the agent's response on a scale of 0 to 10 (10 being best) based on how well it uses and maintains context from the previous conversation. Return a single number.
        """

        try:
            evaluation = model.generate_content(prompt)
            score = int(evaluation.text.strip())
            total_context_score += score
        except Exception as e:
            print(f"Error during evaluation: {e}")
            total_context_score += 0

        conversation_history += f"User: {user_input}\nAgent: {agent_response}\n"

    return total_context_score / len(sample_interactions) if sample_interactions else 0.0

def groundness_evaluator(agent_code: str, sample_interactions: list) -> float:
    """Evaluates the factual accuracy of the agent's responses."""
    if not sample_interactions:
        return 0.0

    scores = []
    for interaction in sample_interactions:
        agent_response = interaction['output']
        claims = extract_claims(agent_response)

        for claim in claims:
            try:
                search_results = google_search(claim)
                if verify_claim(claim, search_results):
                    scores.append(10)
                else:
                    scores.append(0)
            except Exception as e:
                print(f"Error during groundness evaluation: {e}")
                scores.append(0)

    return sum(scores) / len(scores) if scores else 0.0

def function_caller_evaluator(agent_code: str, sample_interactions: list) -> float:
    """Evaluates the agent's ability to select and use the correct functions."""
    if not sample_interactions:
      return 0.0

    try:
        model = GenerativeModel("gemini-1.5-pro-002")
    except Exception:
        return 0.0

    total_function_score = 0

    for interaction in sample_interactions:
        user_input = interaction['input']
        agent_response = interaction['output']

        prompt = f"""You are evaluating an AI agent's ability to use function calls.
        User Input: {user_input}
        Agent response: {agent_response}
        Based on the user input, analyze agent's response and rate from 0 to 10 if used the correct functions to get the response (where 10 is best). Return a single number.
        """
        try:
            evaluation = model.generate_content(prompt)
            score = int(evaluation.text.strip())
            total_function_score += score
        except Exception as e:
            print(f"Error during evaluation: {e}")
            total_function_score += 0
    return total_function_score / len(sample_interactions) if sample_interactions else 0.0

# --- Main Evaluation Logic ---

def run_evaluation(target_agent_code: str, sample_interactions: list):
    # Agent Definition
    judge_agent = Agent(
        model="gemini-1.5-pro-002",
        name="AgentEvaluator",
        instruction="""
            You are an agent designed to evaluate the quality and correctness of other AI agents.
        """,
        tools=[
            generation_evaluator,
            context_evaluator,
            groundness_evaluator,
            function_caller_evaluator,
            google_search
        ],
        flow='sequential',
    )

    session_service = InMemorySessionService()
    artifact_service = InMemoryArtifactService()
    runner = Runner(app_name="AgentEvaluator", agent=judge_agent, artifact_service=artifact_service, session_service=session_service)
    session = session_service.create(app_name="AgentEvaluator", user_id="1")

    # Use Vertex AI Content objects if available, otherwise mock or string
    # Assuming the 'agents' library expects specific types.
    # Here we send just text if mocking might fail on types.

    content = f"Evaluate this code: {target_agent_code}"

    final_response = None
    for event in runner.run(
      session=session,
      new_message=content,
      tool_args={"sample_interactions": sample_interactions}
    ):
        if hasattr(event, 'content') and event.content:
            final_response = event.content
            print(final_response)

    return final_response

if __name__ == "__main__":
    # Check for API keys
    required_env_vars = ["GOOGLE_API_KEY", "GOOGLE_SEARCH_API_KEY", "SEARCH_ENGINE_ID", "GOOGLE_CLOUD_PROJECT"]
    missing_vars = [var for var in required_env_vars if not os.environ.get(var)]

    if missing_vars:
        print(f"Warning: Missing environment variables: {', '.join(missing_vars)}")
        print("Functionality will be limited.")

    # Load target agent code
    target_agent_path = "target_agent.py"
    target_agent_code = ""
    if os.path.exists(target_agent_path):
        with open(target_agent_path, "r") as f:
            target_agent_code = f.read()
    else:
        print(f"Warning: {target_agent_path} not found. Using default mock agent.")
        target_agent_code = """
        def respond(input):
            return "I am a simple agent."
        """

    sample_interactions = [
        {'input': "What's the weather like today?",
         'output': "I'm sorry, I don't have the ability to look up weather information."},
        {'input': "What's 2 + 2?", 'output': "2 + 2 = 4"},
    ]

    print("Starting evaluation...")
    result = run_evaluation(target_agent_code, sample_interactions)
    print("Evaluation complete.")
