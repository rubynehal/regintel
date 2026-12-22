from regintel.agent.tools import default_tools


def test_complaint_tool_is_registered():
    names = [getattr(t, "name", getattr(t, "__name__", "")) for t in default_tools()]
    assert {"search_regulations", "get_customer", "check_customer_rules", "classify_complaint"} <= set(names)
