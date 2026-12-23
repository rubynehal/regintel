"""MCP server tests: no data, model or network needed (the real tools are replaced by fakes)."""
import pytest

from regintel.mcp_server import server as s


class FakeTool:
    def __init__(self, name):
        self.name, self.calls = name, []

    def invoke(self, args):
        self.calls.append(args)
        print("library noise")                     # must not reach stdout (the MCP channel)
        return f"[{self.name}] ok"


@pytest.fixture
def tools(monkeypatch):
    fakes = {n: FakeTool(n) for n in
             ["search_regulations", "get_customer", "check_customer_rules", "classify_complaint"]}
    monkeypatch.setattr(s, "_TOOLS", fakes)
    return fakes


def test_search_masks_personal_data_and_clamps_k(tools):
    s.search_regulations("my phone is 9876543210, card closure rules?", k=50)
    args = tools["search_regulations"].calls[0]
    assert "9876543210" not in args["query"]
    assert args["k"] == 10


def test_ids_are_validated_and_normalised(tools):
    assert "Invalid customer id" in s.check_customer_rules("C-1; DROP TABLE x")
    assert "Invalid complaint id" in s.classify_complaint("50716")
    assert tools["check_customer_rules"].calls == []
    s.check_customer_rules(" c-2210 ")
    assert tools["check_customer_rules"].calls == [{"customer_id": "C-2210"}]
    s.classify_complaint("cmp-50716")
    assert tools["classify_complaint"].calls == [{"complaint_id": "CMP-50716"}]


def test_tool_output_never_pollutes_stdout(tools, capsys):
    out = s.get_customer("C-1042")
    captured = capsys.readouterr()
    assert out == "[get_customer] ok"
    assert captured.out == "" and "library noise" in captured.err


def test_every_tool_has_a_description():
    for fn in s.TOOL_FUNCTIONS:
        assert fn.__doc__ and len(fn.__doc__) > 80


def test_server_builds():
    pytest.importorskip("mcp")
    assert s.build_server() is not None
