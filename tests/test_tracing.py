from regintel.obs import tracing


def test_tracing_is_off_in_tests_and_helpers_are_no_ops():
    assert tracing.enabled() is False

    @tracing.observe("x")
    def f(a):
        return a + 1

    assert f(1) == 2 and f.__name__ == "f"            # undecorated
    assert tracing.langchain_callbacks() == []
    from openai import OpenAI
    assert tracing.openai_class() is OpenAI
    tracing.shutdown()                                  # does nothing, no error


def test_tracing_needs_both_keys(monkeypatch):
    monkeypatch.setenv("REGINTEL_TRACING", "1")
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-x")
    assert tracing.enabled() is False
