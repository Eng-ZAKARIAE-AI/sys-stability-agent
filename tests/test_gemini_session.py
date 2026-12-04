import gc
import weakref

from sys_agent.core.llm import GeminiSession


def test_gemini_session_keeps_client_alive(monkeypatch):
    client_refs = []

    class FakeChats:
        def create(self, **kwargs):
            return object()

    class FakeClient:
        def __init__(self, **kwargs):
            client_refs.append(weakref.ref(self))
            self.chats = FakeChats()

    monkeypatch.setattr("sys_agent.core.llm.genai.Client", FakeClient)

    session = GeminiSession(
        api_key="test-key",
        model="test-model",
        system_instruction="test",
        tools=[],
    )
    gc.collect()

    client = client_refs[0]()
    assert client is not None
    assert session._client is client
