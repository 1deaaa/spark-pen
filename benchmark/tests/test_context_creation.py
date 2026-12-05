"""真实上下文任务的输入充分性与隔离边界。"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "benchmark"))
sys.path.insert(0, str(ROOT / "sft-data-gen"))
from independent_eval import prepare_context_creation as prep
from independent_eval.freeze_eval import load_jsonl
from seed_parser_gate import validate_seed
from independent_eval import run_context_creation as runner
from independent_eval import summarize_context_creation as scorer


def test_eight_distinct_projects_have_balanced_modes_and_no_reference_answer():
    cases = json.loads(prep.CASES.read_text(encoding="utf-8"))
    assert len(cases) == len({c["id"] for c in cases}) == 8
    assert {mode: sum(c["mode"] == mode for c in cases) for mode in ("novel", "script")} == {"novel": 4, "script": 4}
    assert all(len(c["checks"]) == 3 and "reference_answer" not in c for c in cases)


def test_all_fixture_files_pass_actual_markup_parsers(tmp_path):
    for case in json.loads(prep.CASES.read_text(encoding="utf-8")):
        root = tmp_path / case["id"]
        for name, value in prep.seed_files(case).items():
            if isinstance(value, str):
                prep.write_text(root / name, value)
            else:
                prep.write_json(root / name, value)
        gate = validate_seed(root, case["id"], case["mode"])
        assert gate["passed"], gate["errors"]


def test_real_builder_receives_previous_context_and_live_loader_matches(tmp_path):
    report = prep.prepare(tmp_path / "frozen")
    tasks = load_jsonl(tmp_path / "frozen/tasks.jsonl")
    inputs = load_jsonl(tmp_path / "frozen/scriptwriter_inputs.jsonl")
    cards = load_jsonl(tmp_path / "frozen/fact-cards.jsonl")
    assert report["generation_count_per_candidate"] == 16
    for task, row, card in zip(tasks, inputs, cards, strict=True):
        assert [m["role"] for m in task["messages"]] == ["system", "user"]
        assert task["messages"][0]["content"].startswith("[SPARKARC_LANG_POLICY]")
        assert row["builder_trace"]["request_context_chars"] > 0
        previous = Path(card["previous_context_source"]).read_text(encoding="utf-8").strip()
        assert previous in row["author_input"]["context"]
        assert all(quote in task["messages"][1]["content"] for quote in card["source_quotes"].values())
        assert card["reference_answer"] is None
        assert row["author_input"]["feedback"] is None
        assert row["author_input"]["active_inspiration_id"] is None
        assert not task["tools"]


def test_freeze_refuses_existing_directory(tmp_path):
    with pytest.raises(ValueError, match="拒绝覆盖"):
        prep.prepare(tmp_path)


def test_explicit_previous_context_cannot_be_reused_for_multiple_commissions(tmp_path):
    from sparkarc_scriptwriter_context import build_frozen_inputs
    commissions = tmp_path / "commissions.jsonl"
    commissions.write_text('\n'.join(json.dumps({"id": str(i), "project_seed_id": "test"}) for i in range(2)), encoding="utf-8")
    with pytest.raises(ValueError, match="只能绑定一条"):
        build_frozen_inputs(tmp_path, commissions, tmp_path / "unused.jsonl", request_context="真实前文")


class Tokenizer:
    def apply_chat_template(self, *args, **kwargs):
        return "<|im_start|>assistant\n<think>\n"

    def encode(self, text, **kwargs):
        return list(text.encode())


@pytest.mark.parametrize("side,scale", [("baseline", 0.0), ("b1", 1.0)])
@pytest.mark.parametrize("stop,finish", [("eos", "stop"), ("limit", "length"), ("word", "stop_word")])
def test_native_request_records_actual_lora_and_stop_without_semantic_scoring(side, scale, stop, finish):
    task = {"task_id": "synthetic_test", "project_id": "test", "workspace_mode": "novel",
            "seed": {}, "messages": [{"role": "system", "content": "测试"}, {"role": "user", "content": "写作"}],
            "length_spec": {"kind": "explicit", "validator_target": 100, "validator_unit": "chars"}}
    captured = []

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"stop_type": stop, "content": "<conception>保留事实。</conception>\n\n人物把门关上。",
                    "tokens_evaluated": 20, "tokens_predicted": 30,
                    "generation_settings": captured[-1]}

    class Session:
        def post(self, url, **kwargs):
            captured.append(kwargs["json"])
            return Response()

    row = runner.evaluate_one(Session(), "http://127.0.0.1:8092", task, Tokenizer(), 3407, side)
    assert captured[0]["lora"] == [{"id": 0, "scale": scale}]
    assert captured[0]["seed"] == runner.derive_seed(task, 3407)
    assert row["finish_reason"] == finish
    assert row["natural_eos"] == (stop == "eos")
    assert row["semantic_verdict"] == "PENDING_MAIN_AGENT_REVIEW"
    assert row["content"].startswith("<think>\n\n</think>\n\n")


def test_reject_unknown_prefix_and_remote_endpoint(tmp_path):
    class WrongTemplate(Tokenizer):
        def apply_chat_template(self, *args, **kwargs):
            return "other model"

    with pytest.raises(ValueError, match="模板"):
        runner.prompt_ids(WrongTemplate(), [])
    from types import SimpleNamespace
    with pytest.raises(ValueError, match="本机服务"):
        runner.run(SimpleNamespace(endpoint="https://external.invalid", output=tmp_path / "unused"))


def test_effective_lora_mismatch_is_not_accepted_as_baseline():
    payload = {**runner.q8_decoding(0.6, 0.95), "seed": 1, "n_predict": 12288,
               "lora": [{"id": 0, "scale": 0.0}]}
    raw = {"generation_settings": {**payload, "lora": [{"id": 0, "scale": 1.0}]}}
    with pytest.raises(ValueError, match="lora"):
        runner.verify_effective(raw, payload)


def test_training_plan_replays_only_verified_b1_and_does_not_claim_new_data(tmp_path):
    import prepare_context_sft as train_prep
    result = train_prep.prepare(tmp_path / "train")
    copied = (tmp_path / "train/b1-replay-32.jsonl").read_bytes()
    assert train_prep.digest(copied) == train_prep.B1_DATA_SHA
    assert result["new_rows_generated"] == 0
    assert result["status"] == "PLANNED_NOT_TRAIN_READY"
    assert len(result["project_configs"]) == 8
    assert result["recipe"]["resume_adapter"] is None
    policy = json.loads((tmp_path / "train/length-policy.json").read_text(encoding="utf-8"))
    assert len(set(policy["context_soft_ids"])) == 32
    assert not set(policy["context_soft_ids"]) & {r["id"] for r in load_jsonl(tmp_path / "train/b1-replay-32.jsonl")}
    assert result["length_audit"]["minimum_body_chars"] == 800
    with pytest.raises(ValueError, match="拒绝覆盖"):
        train_prep.prepare(tmp_path / "train")


def test_summary_does_not_fail_meaningful_longer_text_or_invent_missing_reviews():
    row = {"task_id": "one", "repeat_seed": 3407, "natural_eos": True, "stop_type": "eos",
           "wall_time_s": 1, "machine": {"hard_pass": True, "ngram_repeat": 0.01,
           "dup_para_ratio": 0, "body_chars": 5000}}
    review = {"task_id": "one", "repeat_seed": 3407, "verdict": "SATISFIED"}
    result = scorer.summarize([row], [review])
    assert result["semantic_satisfied"] == 1
    assert result["semantic_violations"] == 0
    assert scorer.summarize([row], [])["semantic_missing"] == [["one", 3407]]


def test_summary_rejects_duplicate_review():
    row = {"task_id": "one", "repeat_seed": 3407}
    review = {**row, "verdict": "SATISFIED"}
    with pytest.raises(ValueError, match="审阅重复"):
        scorer.summarize([row], [review, review])


def test_real_writer_capture_does_not_construct_llm_and_survives_json_roundtrip(tmp_path, monkeypatch):
    from sparkarc_scriptwriter_context import capture_specialized_messages, frozen_specialized_messages
    from agents.agent_scriptwriter import ScriptwriterAgent

    def forbidden_init(*args, **kwargs):
        raise AssertionError("不得构造真实Agent或绑定计费模型")

    monkeypatch.setattr(ScriptwriterAgent, "__init__", forbidden_init)
    prep.prepare(tmp_path / "source")
    rows = load_jsonl(tmp_path / "source/scriptwriter_inputs.jsonl")
    for frozen in (rows[0], rows[4]):
        captured = capture_specialized_messages(frozen["author_input"])
        assert captured["model_called"] is False
        assert captured["input_truncated"] is False
        assert "@show img:" not in captured["messages"][0]["content"]
        assert all(m["content"] == m["content"].strip() for m in captured["messages"])
        with_capture = {**frozen, "model_input": captured}
        roundtrip = json.loads(json.dumps(with_capture, ensure_ascii=False))
        assert frozen_specialized_messages({}, roundtrip) == captured["messages"]
        copied_messages = frozen_specialized_messages({}, roundtrip)
        copied_messages.append({"role": "assistant", "content": "测试"})
        assert len(roundtrip["model_input"]["messages"]) == 2
        roundtrip["author_input"]["guidance"] += "伪改动"
        with pytest.raises(ValueError, match="身份不符"):
            frozen_specialized_messages({}, roundtrip)


@pytest.mark.parametrize("fixture_index", [0, 4])
@pytest.mark.parametrize("length_policy,body_repeat", [("frozen_window_v1", 650), ("context_soft_v1", 400)])
def test_captured_teacher_projection_and_student_assembly_share_identical_messages(tmp_path, monkeypatch, fixture_index, length_policy, body_repeat):
    import assemble_w200_v2 as assembler
    from specialized_input_projection import build_specialized_projection
    from sparkarc_scriptwriter_context import capture_specialized_messages

    prep.prepare(tmp_path / "source")
    frozen = load_jsonl(tmp_path / "source/scriptwriter_inputs.jsonl")[fixture_index]
    frozen["model_input"] = capture_specialized_messages(frozen["author_input"])
    aid = frozen["commission_id"]
    mode = frozen["author_input"]["workspace_mode"]
    contract = frozen["author_input"]["outline_scene_contract"]
    commission = {"id": aid, "project_seed_id": frozen["project_seed_id"], "mode": mode,
                  "target_chars": 2600, "story_group_id": "group_01", "story_unit": "unit_01_02",
                  "chapter_name": contract["chapter_title"], "scene_name": contract["scene_title"], "length_tier": "expanded",
                  "must_stop_after_current_unit": True}
    candidate = tmp_path / (aid + (".md" if mode == "novel" else ".arc"))
    header = "" if mode == "novel" else f"# {contract['scene_title']}\n\n[旁白]\n"
    candidate.write_text("<conception>测试输入协议一致性。</conception>\n\n" + header + "测试正文" * body_repeat, encoding="utf-8")
    monkeypatch.setattr(assembler, "candidate_path", lambda *_: candidate)
    build_specialized_projection(commission=commission, frozen_row=frozen,
        output_dir=tmp_path / "teacher", candidate_relative_path="workspace/candidates/test.md",
        candidate_absolute_path=str(candidate))
    teacher = json.loads((tmp_path / "teacher/messages.json").read_text(encoding="utf-8"))
    student, _ = assembler.assemble_record({"project_seed_id": frozen["project_seed_id"]}, commission,
        {"id": aid}, created_at="2026-10-18T00:00:00Z", scriptwriter_inputs={aid: frozen},
        author_entry="v3", label_recipe="final_only_v1", model="gemini-3.8-flash-high", length_policy=length_policy)
    assert student["messages"][:-1] == teacher["messages"] == frozen["model_input"]["messages"]
    assert "local invoke capture" in student["prompt_contract"]["message_renderer"]
    assert teacher["renderer"]["module"] == "agents.agent_scriptwriter"
    if length_policy == "context_soft_v1":
        assert student["length_policy"] == length_policy
        assert student["length_spec"]["acceptable_min"] == 800
        assert "acceptable_max" not in student["length_spec"]
    if mode == "script":
        assert teacher["renderer"]["renderer_contains_arc_reference"] is True
        assert teacher["renderer"]["arc_reference_required"] is False
