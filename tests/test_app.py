import json

import pytest

import app as app_module
from config import config
from conversation import store
from tests.conftest import stream_body


@pytest.fixture()
def client():
    store._conversations.clear()
    yield app_module.app.test_client()
    store._conversations.clear()


def sse_events(response):
    """Parse a text/event-stream body into (event, data) pairs."""
    events = []
    for block in response.get_data(as_text=True).strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


# -- page and health ---------------------------------------------------------

@pytest.mark.parametrize("path", ["/", "/static/css/pygments.css", "/static/js/chat.js", "/static/js/markdown.js"])
def test_page_and_assets_are_served(client, path):
    assert client.get(path).status_code == 200


def test_health(client):
    data = client.get("/api/health").get_json()["data"]
    assert (data["status"], data["problems"], data["model"]) == ("ok", [], "gpt-4.1-mini")


# -- conversations -------------------------------------------------------------

def test_conversation_lifecycle(client):
    created = client.post("/api/conversations", json={"title": "  Trip plans  "}).get_json()["data"]
    assert created["title"] == "Trip plans"
    cid = created["id"]

    assert [c["id"] for c in client.get("/api/conversations").get_json()["data"]] == [cid]

    renamed = client.put(f"/api/conversations/{cid}", json={"title": "Paris"}).get_json()["data"]
    assert renamed["title"] == "Paris"
    assert client.get(f"/api/conversations/{cid}").get_json()["data"]["title"] == "Paris"

    assert client.delete(f"/api/conversations/{cid}").get_json()["data"] == {"id": cid, "deleted": True}
    assert client.get("/api/conversations").get_json()["data"] == []


def test_conversation_errors(client):
    cid = client.post("/api/conversations", json={}).get_json()["data"]["id"]
    assert client.put(f"/api/conversations/{cid}", json={"title": "  "}).status_code == 422
    for method, path in [("get", "/api/conversations/nope"), ("put", "/api/conversations/nope"),
                         ("delete", "/api/conversations/nope"), ("post", "/api/conversations/nope/clear")]:
        response = getattr(client, method)(path, json={"title": "x"})
        assert response.status_code == 404, (method, path)
        assert response.get_json() == {"error": True, "message": "Conversation not found."}


# -- markdown ------------------------------------------------------------------

def test_render_markdown_highlights_code_and_tables(client):
    text = "```python\nprint('hi')\n```\n\n| a | b |\n|:--|--:|\n| 1 | 2 |"
    html = client.post("/api/render_markdown", json={"text": text}).get_json()["data"]["html"]
    assert '<div class="codehilite">' in html and '<span class="nb">print</span>' in html
    assert '<th style="text-align: left;">a</th>' in html


@pytest.mark.parametrize(
    ("text", "unwanted"),
    [
        ("Hi <img src=x onerror=alert(1)>", "<img"),
        ("<script>alert(1)</script>", "<script"),
        ("click\n{: onclick=\"alert(1)\" }", "onclick"),
        ("[x](javascript:alert(1))", "javascript:"),
        ("[x](JaVa\tScRiPt:alert(1))", "href"),
        ("[x](&#106;avascript:alert(1))", "href"),
        ("![x](data:text/html,hi)", "src"),
    ],
)
def test_render_markdown_neutralises_html_and_script_urls(client, text, unwanted):
    html = client.post("/api/render_markdown", json={"text": text}).get_json()["data"]["html"]
    assert unwanted not in html


def test_render_markdown_keeps_safe_links(client):
    text = "[a](https://example.com) [b](/docs#x) [c](mailto:a@b.c)"
    html = client.post("/api/render_markdown", json={"text": text}).get_json()["data"]["html"]
    assert html.count("href=") == 3 and 'href="https://example.com"' in html


def test_render_markdown_requires_a_string(client):
    assert client.post("/api/render_markdown", json={"text": 5}).status_code == 422


# -- chat ----------------------------------------------------------------------

@pytest.mark.parametrize("message", ["", "   ", "x" * 20001])
def test_chat_rejects_empty_or_huge_messages(client, message):
    assert client.post("/api/chat", json={"message": message}).status_code == 422


def test_chat_streams_the_reply_and_saves_it(client, openai_http):
    requests, replies = openai_http
    replies["/v1/responses"] = (200, stream_body("Hello there, Sam!"))

    response = client.post("/api/chat", json={"message": "Hi, I'm Sam"})

    assert response.mimetype == "text/event-stream"
    events = sse_events(response)
    names = [name for name, _ in events]
    assert names[0] == "start" and names[-2:] == ["done", "close"]
    assert "".join(data["content"] for name, data in events if name == "delta") == "Hello there, Sam!"
    done = events[-2][1]
    assert done["content"] == "Hello there, Sam!" and done["usage"]["output_tokens"] == 3
    assert done["stopped"] is False

    sent = requests[0]
    assert sent["stream"] is True
    assert sent["model"] == "gpt-4.1-mini"
    assert sent["instructions"] == config.SYSTEM_PROMPT
    assert sent["temperature"] == config.OPENAI_TEMPERATURE
    assert sent["max_output_tokens"] == config.OPENAI_MAX_OUTPUT_TOKENS
    assert sent["input"][-1]["content"] == "Hi, I'm Sam"
    assert "text" not in sent

    conversation = store.get_conversation(response.headers["X-Conversation-Id"]).to_dict()
    assert [(m["role"], m["content"]) for m in conversation["messages"]] == [
        ("user", "Hi, I'm Sam"), ("assistant", "Hello there, Sam!"),
    ]
    assert conversation["messages"][1]["tokens"] == 3


def test_chat_json_mode_asks_for_a_json_object(client, openai_http):
    requests, replies = openai_http
    replies["/v1/responses"] = (200, stream_body('{"ok": true}'))

    client.post("/api/chat", json={"message": "Give JSON", "json_mode": True}).get_data()

    assert requests[0]["text"] == {"format": {"type": "json_object"}}


def test_chat_reports_api_errors_in_the_stream(client, openai_http):
    _, replies = openai_http
    replies["/v1/responses"] = (400, {"error": {"message": "bad model", "type": "invalid_request_error"}})

    response = client.post("/api/chat", json={"message": "Hello"})
    events = sse_events(response)

    assert ("error", {"message": "AI provider returned an error (400)."}) in events
    assert [name for name, _ in events][-2:] == ["done", "close"]
    messages = store.get_conversation(response.headers["X-Conversation-Id"]).messages
    assert [m.role for m in messages] == ["user"]


def test_chat_continues_an_existing_conversation(client, openai_http):
    requests, replies = openai_http
    replies["/v1/responses"] = [(200, stream_body("First answer")), (200, stream_body("Second answer"))]

    first = client.post("/api/chat", json={"message": "First question"})
    cid = first.headers["X-Conversation-Id"]
    first.get_data()
    client.post("/api/chat", json={"message": "Second question", "conversation_id": cid}).get_data()

    assert [(i["role"], i["content"]) for i in requests[1]["input"]] == [
        ("user", "First question"), ("assistant", "First answer"), ("user", "Second question"),
    ]


def test_regenerate_replaces_the_last_reply(client, openai_http):
    _, replies = openai_http
    replies["/v1/responses"] = [(200, stream_body("Old answer")), (200, stream_body("New answer"))]
    first = client.post("/api/chat", json={"message": "Question"})
    cid = first.headers["X-Conversation-Id"]
    first.get_data()

    client.post("/api/chat/regenerate", json={"conversation_id": cid}).get_data()

    assert [m.content for m in store.get_conversation(cid).messages] == ["Question", "New answer"]


def test_regenerate_and_stop_validate_input(client):
    assert client.post("/api/chat/regenerate", json={}).status_code == 422
    assert client.post("/api/chat/regenerate", json={"conversation_id": "nope"}).status_code == 404
    empty = client.post("/api/conversations", json={}).get_json()["data"]["id"]
    assert client.post("/api/chat/regenerate", json={"conversation_id": empty}).status_code == 422
    assert client.post("/api/chat/stop", json={}).status_code == 422
    assert client.post("/api/chat/stop", json={"stream_id": "nope"}).status_code == 404
