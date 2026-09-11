"""覆盖 SparkPen 种子解析 gate 的结构与字段类型边界。"""

from __future__ import annotations

import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SFT_ROOT = Path(__file__).resolve().parents[1]
GATE_PATH = SFT_ROOT / "seed_parser_gate.py"
SOURCE_SEED = SFT_ROOT / "workspace/seeds/w200_scope_comedy_002"


def _load_gate_module():
    spec = importlib.util.spec_from_file_location("sparkpen_seed_parser_gate", GATE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 gate 模块：{GATE_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GATE = _load_gate_module()


class SeedParserGateBoundaryTests(unittest.TestCase):
    """验证 gate 对结构化输入边界的拒绝行为。"""

    def setUp(self) -> None:
        self._temp_dir = tempfile.TemporaryDirectory(prefix="sparkpen-gate-")
        self.seed_dir = Path(self._temp_dir.name) / "seed"
        shutil.copytree(SOURCE_SEED, self.seed_dir)

    def tearDown(self) -> None:
        self._temp_dir.cleanup()

    def _write_json(self, relative_path: str, value: object) -> None:
        path = self.seed_dir / relative_path
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    def _validate(self) -> dict:
        return GATE.validate_seed(self.seed_dir, "w200_scope_comedy_002", "script")

    @staticmethod
    def _has_error(report: dict, code: str, file: str, path: str | None = None) -> bool:
        return any(
            error.get("code") == code
            and error.get("file") == file
            and (path is None or error.get("path") == path)
            for error in report["errors"]
        )

    def test_seed_index_top_level_must_be_object(self) -> None:
        self._write_json("seed_index.json", [])

        report = self._validate()

        self.assertTrue(
            self._has_error(report, "invalid_json_shape", "seed_index.json")
        )

    def test_settings_top_level_must_be_object(self) -> None:
        self._write_json(".sparkarc/settings.json", [])

        report = self._validate()

        self.assertTrue(
            self._has_error(report, "invalid_json_shape", ".sparkarc/settings.json")
        )

    def test_characters_top_level_must_be_object(self) -> None:
        self._write_json("chr/characters.json", [])

        report = self._validate()

        self.assertTrue(
            self._has_error(report, "invalid_json_shape", "chr/characters.json")
        )

    def test_synopsis_theme_wrong_type_is_rejected(self) -> None:
        from story import outline_parser

        parsed_synopsis = {
            "title": "标题",
            "logline": "一句话梗概",
            "themes": 123,
            "narrative_pov": "第三人称",
            "synopsis_text": "正文",
        }
        with patch.object(
            outline_parser, "parse_synopsis_markup", return_value=parsed_synopsis
        ):
            report = self._validate()

        self.assertTrue(
            self._has_error(
                report,
                "synopsis_field_missing",
                "梗概.txt",
                "themes",
            )
        )

    def test_beat_field_wrong_type_is_rejected(self) -> None:
        from story import outline_parser

        beat = {
            "beat_type": "类型",
            "emotional_goal": "情感目标",
            "tension_level": [],
            "pre_state": "前置状态",
            "trigger": "触发",
            "choice_or_action": "行动",
            "post_state": "后置状态",
            "reveal": "揭示",
            "knowledge_change": "知情变化",
            "narrative_action": "动作正文",
        }
        parsed_beats = {"beats": [beat, beat.copy(), beat.copy(), beat.copy()]}
        with patch.object(
            outline_parser, "parse_beat_sheet_markup", return_value=parsed_beats
        ):
            report = self._validate()

        self.assertTrue(
            self._has_error(
                report,
                "beat_field_missing",
                "节拍表.txt",
                "beats[0].tension_level",
            )
        )

    def test_outline_field_wrong_type_is_rejected(self) -> None:
        from story import outline_parser

        def make_scene(index: int) -> dict:
            return {
                "mood": "情绪",
                "tension": "High",
                "characters": ["许一鸣"],
                "location": "地点",
                "time": "时间",
                "pre_state": "前置状态",
                "objective": "目标",
                "conflict": "冲突",
                "turn": "转折",
                "post_state": "后置状态",
                "knowledge_before": "知情前",
                "knowledge_after": "知情后",
                "forbidden_setup": "禁止铺垫",
                "name": f"场景{index}",
            }

        first_scene = make_scene(1)
        first_scene["characters"] = "许一鸣"
        parsed_outline = {
            "title": "标题",
            "summary": "概要",
            "mainTheme": "主题",
            "nodes": [
                {
                    "children": [
                        first_scene,
                        make_scene(2),
                        make_scene(3),
                        make_scene(4),
                    ]
                }
            ],
        }
        with patch.object(
            outline_parser, "parse_outline_markup", return_value=parsed_outline
        ):
            report = self._validate()

        self.assertTrue(
            self._has_error(
                report,
                "outline_field_missing",
                "大纲.txt",
                "story_units[0].characters",
            )
        )


if __name__ == "__main__":
    unittest.main()
