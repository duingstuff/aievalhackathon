
class Agent:
    def __init__(self, model, name, instruction, tools, flow):
        self.model = model
        self.name = name
        self.instruction = instruction
        self.tools = tools
        self.flow = flow

class Runner:
    def __init__(self, app_name, agent, artifact_service, session_service):
        self.app_name = app_name
        self.agent = agent
        self.artifact_service = artifact_service
        self.session_service = session_service

    def run(self, session, new_message, tool_args):
        # Mock run method
        print(f"Runner: Mocking run for message: {new_message}")
        yield MockEvent("Mock response from agent")

class MockEvent:
    def __init__(self, content):
        self.content = content

class InMemorySessionService:
    def create(self, app_name, user_id):
        return "mock_session"

class InMemoryArtifactService:
    pass
