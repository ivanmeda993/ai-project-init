"""Tests for substitute.py — parameter substitution + nested conditional fences.

Covers:
- Plain {{VAR}} substitution
- Conditional fences (positive + NOT)
- Nested fences (the bug found in v0.1 testing)
- Empty / boolean values handled correctly
- Unresolved placeholders detected
- Edge cases: multiple keys with shared prefixes, surrounding whitespace, multi-line content
"""

from __future__ import annotations

import pytest
from substitute import apply_conditionals, apply_substitutions, render, truthy


# ---------------------------------------------------------------------------
# truthy()
# ---------------------------------------------------------------------------

class TestTruthy:
    @pytest.mark.parametrize("v", [True, "true", "yes", "1", "TRUE"])
    def test_returns_true_for_truthy(self, v):
        assert truthy(v) is True

    @pytest.mark.parametrize("v", [False, "false", "no", "0", "", None])
    def test_returns_false_for_falsey(self, v):
        assert truthy(v) is False


# ---------------------------------------------------------------------------
# apply_substitutions()
# ---------------------------------------------------------------------------

class TestSubstitutions:
    def test_simple_replacement(self):
        out, missed = apply_substitutions("hello {{NAME}}", {"NAME": "world"})
        assert out == "hello world"
        assert missed == []

    def test_multiple_occurrences(self):
        out, _ = apply_substitutions("{{X}} and {{X}}", {"X": "foo"})
        assert out == "foo and foo"

    def test_unresolved_placeholder_reported(self):
        out, missed = apply_substitutions("{{KNOWN}} {{UNKNOWN}}", {"KNOWN": "ok"})
        assert out == "ok {{UNKNOWN}}"
        assert missed == ["UNKNOWN"]

    def test_boolean_values_skipped(self):
        # Booleans are for conditional fences, not direct substitution.
        out, missed = apply_substitutions("flag={{FLAG}}", {"FLAG": True})
        assert out == "flag={{FLAG}}"
        assert missed == ["FLAG"]

    def test_empty_string_substitutes_cleanly(self):
        out, missed = apply_substitutions("path={{PATH}}/end", {"PATH": ""})
        assert out == "path=/end"
        assert missed == []

    def test_longest_key_first_avoids_collision(self):
        # If we replaced FOO before FOO_BAR, we'd get wrong output.
        out, _ = apply_substitutions(
            "{{FOO_BAR}} and {{FOO}}",
            {"FOO_BAR": "long-value", "FOO": "short-value"},
        )
        assert out == "long-value and short-value"

    def test_repeated_substitution_in_multiline_text(self):
        text = "line1 {{X}}\nline2 {{X}} {{X}}\nline3"
        out, missed = apply_substitutions(text, {"X": "v"})
        assert out == "line1 v\nline2 v v\nline3"
        assert missed == []

    def test_placeholder_with_punctuation_around_it(self):
        out, _ = apply_substitutions(
            "[{{NAME}}](#{{NAME}}) — done.",
            {"NAME": "section"},
        )
        assert out == "[section](#section) — done."

    def test_chained_substitution_resolves_transitively(self):
        # When a value contains another placeholder, apply_substitutions resolves
        # the chain: {{A}} -> {{B}} -> boom.
        out, missed = apply_substitutions(
            "{{A}}",
            {"A": "{{B}}", "B": "boom"},
        )
        assert out == "boom"
        assert missed == []

    def test_chain_with_missing_terminal_value_is_reported(self):
        # If the chain ends with an unresolved placeholder, it stays in the
        # output and is reported as missed.
        out, missed = apply_substitutions(
            "{{A}}",
            {"A": "{{B}}"},
        )
        assert out == "{{B}}"
        assert missed == ["B"]


# ---------------------------------------------------------------------------
# apply_conditionals() — positive cases
# ---------------------------------------------------------------------------

class TestConditionalsPositive:
    def test_keeps_block_when_flag_true(self):
        text = "before\n<!-- if FLAG -->\nkept\n<!-- /if -->\nafter"
        out = apply_conditionals(text, {"FLAG": True})
        assert "kept" in out
        assert "<!-- if" not in out
        assert "<!-- /if" not in out

    def test_drops_block_when_flag_false(self):
        text = "before\n<!-- if FLAG -->\ngone\n<!-- /if -->\nafter"
        out = apply_conditionals(text, {"FLAG": False})
        assert "gone" not in out
        assert "before" in out
        assert "after" in out
        assert "<!-- if" not in out

    def test_drops_block_when_flag_missing(self):
        text = "<!-- if MISSING -->\ndropped\n<!-- /if -->keep"
        out = apply_conditionals(text, {})
        assert "dropped" not in out
        assert "keep" in out

    def test_multiple_independent_blocks(self):
        text = (
            "<!-- if A -->\nA-content\n<!-- /if -->\n"
            "between\n"
            "<!-- if B -->\nB-content\n<!-- /if -->"
        )
        out = apply_conditionals(text, {"A": True, "B": False})
        assert "A-content" in out
        assert "B-content" not in out
        assert "between" in out

    def test_block_with_only_whitespace_inside(self):
        text = "before\n<!-- if X -->\n\n\n<!-- /if -->\nafter"
        out = apply_conditionals(text, {"X": True})
        assert "before" in out
        assert "after" in out
        assert "<!-- if" not in out


# ---------------------------------------------------------------------------
# apply_conditionals() — NOT cases
# ---------------------------------------------------------------------------

class TestConditionalsNot:
    def test_not_keeps_when_flag_false(self):
        text = "<!-- if NOT FLAG -->\nkept\n<!-- /if -->"
        out = apply_conditionals(text, {"FLAG": False})
        assert "kept" in out

    def test_not_drops_when_flag_true(self):
        text = "<!-- if NOT FLAG -->\ngone\n<!-- /if -->"
        out = apply_conditionals(text, {"FLAG": True})
        assert "gone" not in out

    def test_not_keeps_when_flag_missing(self):
        text = "<!-- if NOT MISSING -->\nkept\n<!-- /if -->"
        out = apply_conditionals(text, {})
        assert "kept" in out


# ---------------------------------------------------------------------------
# Nested fences — the bug that was caught in test runs
# ---------------------------------------------------------------------------

class TestNestedConditionals:
    def test_nested_inner_kept_when_both_true(self):
        text = (
            "<!-- if OUTER -->\n"
            "outer-start\n"
            "<!-- if INNER -->\n"
            "inner-content\n"
            "<!-- /if -->\n"
            "outer-end\n"
            "<!-- /if -->"
        )
        out = apply_conditionals(text, {"OUTER": True, "INNER": True})
        assert "outer-start" in out
        assert "inner-content" in out
        assert "outer-end" in out
        assert "<!-- if" not in out

    def test_nested_inner_dropped_when_inner_false(self):
        text = (
            "<!-- if OUTER -->\n"
            "outer-start\n"
            "<!-- if INNER -->\n"
            "inner-content\n"
            "<!-- /if -->\n"
            "outer-end\n"
            "<!-- /if -->"
        )
        out = apply_conditionals(text, {"OUTER": True, "INNER": False})
        assert "outer-start" in out
        assert "inner-content" not in out
        assert "outer-end" in out

    def test_nested_outer_drops_with_inner_orphan_handled(self):
        """Regression test for the bug where nested </if> left the outer </if> orphaned."""
        text = (
            "<!-- if NOT OUTER -->\n"
            "<!-- if INNER -->\n"
            "deep-content\n"
            "<!-- /if -->\n"
            "<!-- /if -->\n"
            "tail"
        )
        out = apply_conditionals(text, {"OUTER": True, "INNER": True})
        assert "deep-content" not in out
        assert "<!-- if" not in out
        assert "<!-- /if" not in out
        assert "tail" in out

    def test_three_levels_deep_all_true(self):
        text = (
            "<!-- if A -->\n"
            "<!-- if B -->\n"
            "<!-- if C -->\n"
            "deepest\n"
            "<!-- /if -->\n"
            "<!-- /if -->\n"
            "<!-- /if -->"
        )
        out = apply_conditionals(text, {"A": True, "B": True, "C": True})
        assert "deepest" in out
        assert "<!-- if" not in out

    def test_three_levels_deep_middle_false(self):
        text = (
            "<!-- if A -->\n"
            "<!-- if B -->\n"
            "deepest\n"
            "<!-- /if -->\n"
            "<!-- /if -->"
        )
        out = apply_conditionals(text, {"A": True, "B": False})
        assert "deepest" not in out
        assert "<!-- if" not in out

    def test_unclosed_fence_raises(self):
        text = "<!-- if FLAG -->\nno close"
        with pytest.raises(ValueError, match="Unclosed conditional"):
            apply_conditionals(text, {"FLAG": True})


# ---------------------------------------------------------------------------
# Full render() — integration
# ---------------------------------------------------------------------------

class TestRender:
    def test_substitution_after_conditional(self):
        text = (
            "# {{PROJECT_NAME}}\n"
            "<!-- if HAS_FEATURE -->\n"
            "Feature path: {{FEATURE_PATH}}\n"
            "<!-- /if -->"
        )
        params = {
            "PROJECT_NAME": "ExampleProj",
            "HAS_FEATURE": True,
            "FEATURE_PATH": "src/feature",
        }
        out, missed = render(text, params)
        assert out.startswith("# ExampleProj")
        assert "Feature path: src/feature" in out
        assert missed == []

    def test_dropped_block_does_not_emit_unresolved(self):
        # When a block is dropped, the placeholders inside it should not be
        # reported as unresolved.
        text = (
            "<!-- if HAS_X -->\n"
            "{{X_NAME}} {{X_VERSION}}\n"
            "<!-- /if -->\n"
            "always"
        )
        out, missed = render(text, {"HAS_X": False})
        assert "always" in out.strip()
        assert missed == []

    def test_render_only_generic_placeholders(self):
        """The current shared CLAUDE.md only uses {{PROJECT_NAME}}.

        This test mirrors the actual content of assets/shared/CLAUDE.md to
        verify substitute.py handles the trivial case after the v0.2 redesign
        dropped all pack-era placeholders.
        """
        text = (
            "# {{PROJECT_NAME}}\n\n"
            "See @AGENTS.md for all project instructions, conventions, and architecture details.\n"
        )
        out, missed = render(text, {"PROJECT_NAME": "ExampleProj"})
        assert out.startswith("# ExampleProj")
        assert "@AGENTS.md" in out
        assert missed == []

    def test_render_missing_param_reported(self):
        text = "Hello {{NAME}} from {{ORG}}"
        out, missed = render(text, {"NAME": "Ada"})
        assert "Hello Ada from {{ORG}}" == out
        assert missed == ["ORG"]
