import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "skills" / "dialectica" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from decision_log import (  # noqa: E402
    REQUIRED_STAGES,
    RISK_DOMAINS,
    init_session,
    main,
    next_adr_number,
    record_stage,
    slugify,
    validate_session,
)


def _valid_frame() -> dict:
    return {
        "constraints": ["Team size is 3 engineers", "Zero external SaaS egress allowed"],
        "initial_leaning": "LiteLLM Proxy",
        "success_criteria": "Sub-100ms gateway overhead and clean multi-provider fallback",
    }


def _valid_interrogate() -> dict:
    return {
        "qa": [
            {
                "question": "What happens when the proxy itself becomes a single point of failure?",
                "answer": "Deploy 2 replicas behind health-checked internal LB with local timeout fallback.",
            }
        ],
        "detected_fallacies": ["Hype-Driven Development"],
    }


def _valid_steelman() -> dict:
    return {
        "counter_case": "Direct Ollama avoids a central proxy SPOF and simplifies local GPU scheduling.",
        "pre_mortem_6m": "In 6 months, custom routing patches fork upstream LiteLLM and break upgrades.",
    }


def _valid_risk_scan(options: list[str]) -> dict:
    scores = {}
    pros_cons = {}
    for opt in options:
        scores[opt] = {
            domain: {"score": 3, "note": f"{opt} moderate risk on {domain}"}
            for domain in RISK_DOMAINS
        }
        pros_cons[opt] = {
            "pros": [f"{opt} pro 1"],
            "cons": [f"{opt} con 1"],
        }
    return {"scores": scores, "pros_cons": pros_cons}


class TestDecisionLog(unittest.TestCase):
    def test_slugify_turkish_and_traversal(self) -> None:
        self.assertEqual(
            slugify("../LiteLLM vs Ollama: Güvenlik & Maliyet?"),
            "litellm-vs-ollama-guvenlik-maliyet",
        )
        self.assertEqual(
            slugify("Çağrı İşlemi Şüpheli Öç Üzüm"),
            "cagri-islemi-supheli-oc-uzum",
        )
        self.assertEqual(slugify("Café Crème & Naïve"), "cafe-creme-naive")
        self.assertEqual(slugify("../../"), "decision")
        self.assertEqual(slugify("..."), "decision")
        self.assertEqual(slugify("   "), "decision")
        self.assertRegex(slugify("a/../../../b?c=1"), r"^[a-z0-9-]+$")

    def test_next_adr_number(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "adrs"
            self.assertEqual(next_adr_number(out_dir), 1)
            out_dir.mkdir()
            self.assertEqual(next_adr_number(out_dir), 1)
            (out_dir / "notes.md").write_text("ignore", encoding="utf-8")
            (out_dir / "001-first.md").write_text("# 1", encoding="utf-8")
            (out_dir / "003-third.md").write_text("# 3", encoding="utf-8")
            self.assertEqual(next_adr_number(out_dir), 4)

    def test_init_rejects_fewer_than_two_options_and_invalid_options(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            session_path = Path(tmpdir) / "session.json"
            rc = main(
                [
                    "init",
                    "--topic",
                    "Only One",
                    "--options",
                    "Ollama",
                    "--session",
                    str(session_path),
                ]
            )
            self.assertEqual(rc, 2)
            self.assertFalse(session_path.exists())

            with self.assertRaises(ValueError):
                init_session("Topic", ["Ollama", "   "], session_path)
            with self.assertRaises(ValueError):
                init_session("Topic", ["Ollama", "Ollama"], session_path)
            with self.assertRaises(ValueError):
                init_session("Topic", ["Ollama", "ollama"], session_path)
            with self.assertRaises(ValueError):
                init_session("   ", ["Ollama", "LiteLLM"], session_path)

    def test_init_and_record_reject_symlink_targets(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            real_target = root / "real.json"
            real_target.write_text("{}", encoding="utf-8")
            symlink_session = root / "link.json"
            symlink_session.symlink_to(real_target)

            with self.assertRaises(ValueError):
                init_session("Test Topic", ["Option A", "Option B"], symlink_session)
            self.assertEqual(
                main(
                    [
                        "init",
                        "--topic",
                        "Test Topic",
                        "--options",
                        "Option A",
                        "Option B",
                        "--session",
                        str(symlink_session),
                    ]
                ),
                2,
            )

            # Symlink parent directory also rejected
            real_dir = root / "real_dir"
            real_dir.mkdir()
            link_dir = root / "link_dir"
            link_dir.symlink_to(real_dir)
            with self.assertRaises(ValueError):
                init_session("Test Topic", ["Option A", "Option B"], link_dir / "s.json")

            # Valid session replaced by symlink before record_stage is rejected
            valid_session = root / "valid.json"
            init_session("Test Topic", ["Option A", "Option B"], valid_session)
            valid_session.unlink()
            valid_session.symlink_to(real_target)
            with self.assertRaises(ValueError):
                record_stage(valid_session, "FRAME", _valid_frame())
            self.assertEqual(real_target.read_text(encoding="utf-8"), "{}")

    def test_validate_fails_when_stages_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            session_path = Path(tmpdir) / "session.json"
            session = init_session("LiteLLM vs Ollama", ["LiteLLM Proxy", "Ollama"], session_path)
            valid, missing, errors = validate_session(session)
            self.assertFalse(valid)
            self.assertEqual(missing, list(REQUIRED_STAGES))
            self.assertEqual(errors, [])

            rc = main(["validate", "--session", str(session_path)])
            self.assertEqual(rc, 2)

            rc_missing_file = main(["validate", "--session", str(Path(tmpdir) / "nope.json")])
            self.assertEqual(rc_missing_file, 2)

    def test_record_stage_validates_risk_scan_domains_types_and_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            session_path = Path(tmpdir) / "session.json"
            options = ["LiteLLM Proxy", "Ollama"]
            init_session("LiteLLM vs Ollama", options, session_path)

            # Missing domain ("security")
            bad_missing_domain = _valid_risk_scan(options)
            del bad_missing_domain["scores"]["LiteLLM Proxy"]["security"]
            with self.assertRaises(ValueError):
                record_stage(session_path, "RISK_SCAN", bad_missing_domain)

            # Score out of bounds (6 and 0)
            bad_high = _valid_risk_scan(options)
            bad_high["scores"]["Ollama"]["security"]["score"] = 6
            with self.assertRaises(ValueError):
                record_stage(session_path, "RISK_SCAN", bad_high)

            bad_low = _valid_risk_scan(options)
            bad_low["scores"]["Ollama"]["security"]["score"] = 0
            with self.assertRaises(ValueError):
                record_stage(session_path, "RISK_SCAN", bad_low)

            # Boolean rejected as score (bool is subclass of int in Python)
            bad_bool = _valid_risk_scan(options)
            bad_bool["scores"]["Ollama"]["security"]["score"] = True
            with self.assertRaises(ValueError):
                record_stage(session_path, "RISK_SCAN", bad_bool)

            bad_bool_false = _valid_risk_scan(options)
            bad_bool_false["scores"]["Ollama"]["cost"]["score"] = False
            with self.assertRaises(ValueError):
                record_stage(session_path, "RISK_SCAN", bad_bool_false)

            # Float / str rejected as score
            bad_float = _valid_risk_scan(options)
            bad_float["scores"]["Ollama"]["cost"]["score"] = 3.0
            with self.assertRaises(ValueError):
                record_stage(session_path, "RISK_SCAN", bad_float)

            # Missing option in scores or pros_cons
            bad_missing_opt = _valid_risk_scan(options)
            del bad_missing_opt["scores"]["Ollama"]
            with self.assertRaises(ValueError):
                record_stage(session_path, "RISK_SCAN", bad_missing_opt)

            bad_missing_pc = _valid_risk_scan(options)
            del bad_missing_pc["pros_cons"]["Ollama"]
            with self.assertRaises(ValueError):
                record_stage(session_path, "RISK_SCAN", bad_missing_pc)

            # Empty pros/cons list or blank string item rejected
            bad_empty_pros = _valid_risk_scan(options)
            bad_empty_pros["pros_cons"]["Ollama"]["pros"] = []
            with self.assertRaises(ValueError):
                record_stage(session_path, "RISK_SCAN", bad_empty_pros)

            bad_blank_cons = _valid_risk_scan(options)
            bad_blank_cons["pros_cons"]["Ollama"]["cons"] = ["   "]
            with self.assertRaises(ValueError):
                record_stage(session_path, "RISK_SCAN", bad_blank_cons)

            # Record all 4 valid stages via Python & CLI
            record_stage(session_path, "FRAME", _valid_frame())
            interrogate_empty_fallacies = _valid_interrogate()
            interrogate_empty_fallacies["detected_fallacies"] = []
            record_stage(session_path, "INTERROGATE", interrogate_empty_fallacies)
            record_stage(session_path, "STEELMAN", _valid_steelman())

            rc_record = main(
                [
                    "record",
                    "--session",
                    str(session_path),
                    "--stage",
                    "RISK_SCAN",
                    "--data",
                    json.dumps(_valid_risk_scan(options)),
                ]
            )
            self.assertEqual(rc_record, 0)

            loaded = json.loads(session_path.read_text(encoding="utf-8"))
            self.assertEqual(validate_session(loaded), (True, [], []))
            self.assertEqual(main(["validate", "--session", str(session_path)]), 0)

    def test_stage_schema_rejects_malformed_frame_interrogate_steelman(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            session_path = Path(tmpdir) / "session.json"
            init_session("DB Choice", ["Postgres", "SQLite"], session_path)

            # Unknown stage
            with self.assertRaises(ValueError):
                record_stage(session_path, "VERDICT", {})

            # FRAME invalid cases
            bad_frame = _valid_frame()
            bad_frame["constraints"] = []
            with self.assertRaises(ValueError):
                record_stage(session_path, "FRAME", bad_frame)

            bad_frame2 = _valid_frame()
            bad_frame2["success_criteria"] = "   "
            with self.assertRaises(ValueError):
                record_stage(session_path, "FRAME", bad_frame2)

            # INTERROGATE invalid cases
            bad_interrogate = _valid_interrogate()
            bad_interrogate["qa"] = [{"question": "Q", "answer": ""}]
            with self.assertRaises(ValueError):
                record_stage(session_path, "INTERROGATE", bad_interrogate)

            # STEELMAN invalid cases
            bad_steelman = _valid_steelman()
            bad_steelman["pre_mortem_6m"] = ""
            with self.assertRaises(ValueError):
                record_stage(session_path, "STEELMAN", bad_steelman)

            # CLI bad JSON
            rc = main(
                [
                    "record",
                    "--session",
                    str(session_path),
                    "--stage",
                    "FRAME",
                    "--data",
                    "{not-json",
                ]
            )
            self.assertEqual(rc, 2)

    def test_record_via_data_file_dangling_symlink_and_tampered_validate(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            dangling = root / "dangling.json"
            dangling.symlink_to(root / "does_not_exist.json")
            with self.assertRaises(ValueError):
                init_session("Topic", ["Opt A", "Opt B"], dangling)

            session_path = root / "session.json"
            init_session("Cache Choice", ["Redis", "Valkey"], session_path)

            frame_file = root / "frame.json"
            frame_file.write_text(json.dumps(_valid_frame()), encoding="utf-8")
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(session_path),
                        "--stage",
                        "FRAME",
                        "--data-file",
                        str(frame_file),
                    ]
                ),
                0,
            )

            record_stage(session_path, "INTERROGATE", _valid_interrogate())
            record_stage(session_path, "STEELMAN", _valid_steelman())
            record_stage(session_path, "RISK_SCAN", _valid_risk_scan(["Redis", "Valkey"]))

            # Tamper score to boolean in JSON directly and confirm validate_session + CLI reject it
            tampered = json.loads(session_path.read_text(encoding="utf-8"))
            tampered["stages"]["RISK_SCAN"]["scores"]["Redis"]["security"]["score"] = True
            session_path.write_text(json.dumps(tampered), encoding="utf-8")

            valid, missing, errors = validate_session(tampered)
            self.assertFalse(valid)
            self.assertEqual(missing, [])
            self.assertTrue(any("score must be an integer between 1 and 5" in e for e in errors))
            self.assertEqual(main(["validate", "--session", str(session_path)]), 2)

    def test_record_cli_json_and_json_file_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            session_path = root / "session.json"
            options = ["LiteLLM Proxy", "Ollama"]
            init_session("LiteLLM vs Ollama", options, session_path)

            frame_file = root / "frame.json"
            frame_file.write_text(json.dumps(_valid_frame()), encoding="utf-8")
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(session_path),
                        "--stage",
                        "FRAME",
                        "--json-file",
                        str(frame_file),
                    ]
                ),
                0,
            )
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(session_path),
                        "--stage",
                        "INTERROGATE",
                        "--json",
                        json.dumps(_valid_interrogate()),
                    ]
                ),
                0,
            )
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(session_path),
                        "--stage",
                        "STEELMAN",
                        "--json",
                        json.dumps(_valid_steelman()),
                    ]
                ),
                0,
            )

            # Invalid RISK_SCAN via --json returns exit 2
            bad_risk = _valid_risk_scan(options)
            bad_risk["scores"]["Ollama"]["security"]["score"] = 9
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(session_path),
                        "--stage",
                        "RISK_SCAN",
                        "--json",
                        json.dumps(bad_risk),
                    ]
                ),
                2,
            )

            # Invalid RISK_SCAN via --json-file returns exit 2
            bad_risk_file = root / "bad_risk.json"
            bad_risk_file.write_text(json.dumps(bad_risk), encoding="utf-8")
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(session_path),
                        "--stage",
                        "RISK_SCAN",
                        "--json-file",
                        str(bad_risk_file),
                    ]
                ),
                2,
            )

            # Valid RISK_SCAN via --json returns exit 0
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(session_path),
                        "--stage",
                        "RISK_SCAN",
                        "--json",
                        json.dumps(_valid_risk_scan(options)),
                    ]
                ),
                0,
            )

    def test_validate_cli_stdout_json_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            session_path = Path(tmpdir) / "session.json"
            options = ["Postgres", "SQLite"]
            init_session("DB Choice", options, session_path)

            buf_invalid = io.StringIO()
            with contextlib.redirect_stdout(buf_invalid):
                rc_invalid = main(["validate", "--session", str(session_path)])
            self.assertEqual(rc_invalid, 2)
            out_invalid = json.loads(buf_invalid.getvalue())
            self.assertEqual(
                out_invalid,
                {
                    "valid": False,
                    "missing_stages": list(REQUIRED_STAGES),
                    "errors": [],
                },
            )

            record_stage(session_path, "FRAME", _valid_frame())
            record_stage(session_path, "INTERROGATE", _valid_interrogate())
            record_stage(session_path, "STEELMAN", _valid_steelman())
            record_stage(session_path, "RISK_SCAN", _valid_risk_scan(options))

            buf_valid = io.StringIO()
            with contextlib.redirect_stdout(buf_valid):
                rc_valid = main(["validate", "--session", str(session_path)])
            self.assertEqual(rc_valid, 0)
            out_valid = json.loads(buf_valid.getvalue())
            self.assertEqual(
                out_valid,
                {
                    "valid": True,
                    "missing_stages": [],
                    "errors": [],
                },
            )

    def test_ancestor_symlink_and_symlink_json_file_and_validate_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            real_dir = root / "real_dir"
            real_dir.mkdir()
            link_dir = root / "link_dir"
            link_dir.symlink_to(real_dir)

            # Deeply nested path under a symlinked ancestor directory
            nested_session = link_dir / "nested" / "deep" / "session.json"
            self.assertEqual(
                main(
                    [
                        "init",
                        "--topic",
                        "Ancestor Symlink Test",
                        "--options",
                        "Option A",
                        "Option B",
                        "--session",
                        str(nested_session),
                    ]
                ),
                2,
            )
            self.assertFalse((real_dir / "nested").exists())

            # Real session in normal dir
            real_session = root / "session.json"
            init_session("Normal Topic", ["Option A", "Option B"], real_session)

            # Symlinked --json-file rejected with exit 2
            real_payload = root / "frame.json"
            real_payload.write_text(json.dumps(_valid_frame()), encoding="utf-8")
            link_payload = root / "link_frame.json"
            link_payload.symlink_to(real_payload)
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(real_session),
                        "--stage",
                        "FRAME",
                        "--json-file",
                        str(link_payload),
                    ]
                ),
                2,
            )

            # Symlinked validate --session rejected with exit 2
            link_session = root / "link_session.json"
            link_session.symlink_to(real_session)
            self.assertEqual(main(["validate", "--session", str(link_session)]), 2)

    def test_non_object_deeply_nested_and_oversized_json_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            session_path = root / "session.json"
            init_session("Payload Hardening", ["Opt A", "Opt B"], session_path)

            # Non-object JSON payload "[]"
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(session_path),
                        "--stage",
                        "FRAME",
                        "--json",
                        "[]",
                    ]
                ),
                2,
            )

            # Deeply nested JSON "[" * 2000 (triggers RecursionError in json.loads)
            deeply_nested = "[" * 2000
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(session_path),
                        "--stage",
                        "FRAME",
                        "--json",
                        deeply_nested,
                    ]
                ),
                2,
            )
            deep_file = root / "deep.json"
            deep_file.write_text(deeply_nested, encoding="utf-8")
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(session_path),
                        "--stage",
                        "FRAME",
                        "--json-file",
                        str(deep_file),
                    ]
                ),
                2,
            )

            # Oversized JSON (> 1 MiB)
            oversized = json.dumps({"constraints": ["x" * (1_048_576 + 100)]})
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(session_path),
                        "--stage",
                        "FRAME",
                        "--json",
                        oversized,
                    ]
                ),
                2,
            )
            oversized_file = root / "oversized.json"
            oversized_file.write_text(oversized, encoding="utf-8")
            self.assertEqual(
                main(
                    [
                        "record",
                        "--session",
                        str(session_path),
                        "--stage",
                        "FRAME",
                        "--json-file",
                        str(oversized_file),
                    ]
                ),
                2,
            )

    def test_init_with_out_dir_and_omitted_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "decisions"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = main(
                    [
                        "init",
                        "--topic",
                        "LiteLLM vs Ollama: Güvenlik",
                        "--options",
                        "LiteLLM Proxy",
                        "Ollama",
                        "--out-dir",
                        str(out_dir),
                    ]
                )
            self.assertEqual(rc, 0)
            expected_path = out_dir / ".dialectica-litellm-vs-ollama-guvenlik.json"
            self.assertTrue(expected_path.is_file())
            stdout_data = json.loads(buf.getvalue())
            self.assertEqual(stdout_data["status"], "initialized")
            self.assertEqual(stdout_data["slug"], "litellm-vs-ollama-guvenlik")
            self.assertEqual(Path(stdout_data["session"]), expected_path)


if __name__ == "__main__":
    unittest.main()
