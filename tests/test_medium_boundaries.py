from unittest.mock import patch

from goetia import marbas


def test_scripted_refinement_does_not_read_phase_or_language_from_prompt(tmp_path):
    for name, content in (
        ("attempt_1.py", "first"),
        ("attempt_2.py", "second"),
        ("refine.py", "python refinement"),
        ("refine.rs", "rust refinement"),
    ):
        (tmp_path / name).write_text(content, encoding="utf-8")
    medium = marbas.ScriptedMedium(tmp_path)

    assert medium.write("你是扎岡") == "first"
    assert medium.refine("No persona or fenced code here.", lang="rust") == "rust refinement"
    assert medium.refine("Example:\n```rust\n", lang="python") == "python refinement"
    assert medium.write("next") == "second"


def test_inbox_reuse_ignores_legacy_and_previous_run_answers(tmp_path):
    (tmp_path / "answer_1.md").write_text("legacy answer", encoding="utf-8")
    earlier = marbas.InboxMedium(tmp_path)
    (earlier.inbox / "answer_1.md").write_text("earlier answer", encoding="utf-8")
    current = marbas.InboxMedium(tmp_path)
    assert earlier.inbox != current.inbox
    assert current.inbox.parent == tmp_path.resolve()

    def reply_when_waiting(seconds):
        if seconds == 1:
            question = current.inbox / "prompt_1.md"
            assert question.read_text(encoding="utf-8") == "new prompt"
            question.with_name("answer_1.md").write_text("current answer", encoding="utf-8")

    with patch("time.sleep", side_effect=reply_when_waiting):
        assert current.write("new prompt") == "current answer"
    assert (earlier.inbox / "answer_1.md").read_text(encoding="utf-8") == "earlier answer"


def test_inbox_keeps_turn_order_inside_a_single_run(tmp_path, capsys):
    medium = marbas.InboxMedium(tmp_path)

    def reply_when_waiting(seconds):
        if seconds == 1:
            prompt = next(p for p in medium.inbox.glob("prompt_*.md")
                          if not p.with_name(p.name.replace("prompt_", "answer_")).exists())
            answer = prompt.with_name(prompt.name.replace("prompt_", "answer_"))
            answer.write_text("reply: " + prompt.read_text(encoding="utf-8"), encoding="utf-8")

    with patch("time.sleep", side_effect=reply_when_waiting):
        assert medium.write("draft") == "reply: draft"
        assert medium.write("refinement") == "reply: refinement"
    output = capsys.readouterr().out
    for name in ("prompt_1.md", "answer_1.md", "prompt_2.md", "answer_2.md"):
        assert str(medium.inbox / name) in output
