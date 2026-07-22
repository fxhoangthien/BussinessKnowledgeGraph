"""Static contract, security, and accessibility tests for static/index.html.

These tests parse the single-page UI as text and assert on the rendering
contract: which API fields are consumed, that every dynamic value passes
through escapeHtml before entering markup, and that accessibility and
responsive affordances are present.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

HTML = (Path(__file__).parents[1] / "static" / "index.html").read_text(
    encoding="utf-8"
)


def _extract_function(name: str) -> str:
    marker = f"function {name}("
    start = HTML.index(marker)
    depth = 0
    for i in range(start, len(HTML)):
        ch = HTML[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return HTML[start : i + 1]
    raise AssertionError(f"could not extract function {name}")


class EditorialLayoutTests(unittest.TestCase):
    def test_editorial_components_exist(self) -> None:
        for token in (
            'class="masthead"',
            'class="chat-shell"',
            'class="composer"',
            ".entity-card",
            ".relation-chip",
            ".citation-card",
            ".citation-badge",
            "@media (max-width: 640px)",
        ):
            self.assertIn(token, HTML)

    def test_product_identity_is_business_os(self) -> None:
        self.assertIn("Business OS Handbook", HTML)
        self.assertIn('<html lang="vi">', HTML)
        self.assertNotIn("Qui Nhơn", HTML)

    def test_eyebrow_uses_aa_compliant_gold(self) -> None:
        self.assertIn("--gold: #76531d;", HTML)

    def test_no_external_network_dependencies(self) -> None:
        self.assertNotRegex(HTML, r'<script[^>]+src=')
        self.assertNotRegex(HTML, r'<link[^>]+href=')
        self.assertNotIn("https://cdn", HTML)


class AccessibilityTests(unittest.TestCase):
    def test_input_has_accessible_label(self) -> None:
        self.assertIn('<label for="q" class="sr-only">Câu hỏi</label>', HTML)
        self.assertIn('id="q"', HTML)
        self.assertIn(".sr-only", HTML)

    def test_log_announces_updates(self) -> None:
        self.assertIn('aria-live="polite"', HTML)

    def test_chat_region_is_labelled(self) -> None:
        self.assertIn('aria-label="Cuộc trò chuyện"', HTML)

    def test_touch_targets_meet_minimum_size(self) -> None:
        self.assertIn("min-height: 44px", HTML)

    def test_log_toggles_aria_busy_during_fetch(self) -> None:
        self.assertIn('aria-busy="false"', HTML)
        self.assertIn("log.setAttribute('aria-busy', 'true')", HTML)
        self.assertIn("log.setAttribute('aria-busy', 'false')", HTML)


class SafeMarkdownTests(unittest.TestCase):
    def test_markdown_helpers_exist(self) -> None:
        for name in ("renderMarkdown", "formatInline", "escapeHtml"):
            self.assertIn(f"function {name}(", HTML)

    def test_escape_runs_before_inline_formatting(self) -> None:
        md = _extract_function("renderMarkdown")
        self.assertLess(md.index("escapeHtml(text)"), md.index("formatInline("))

    def test_escape_covers_quotes_and_angle_brackets(self) -> None:
        esc = _extract_function("escapeHtml")
        for entity in ("&amp;", "&lt;", "&gt;", "&quot;", "&#39;"):
            self.assertIn(entity, esc)

    def test_headings_receive_inline_formatting(self) -> None:
        md = _extract_function("renderMarkdown")
        self.assertIn("'<h2>' + formatInline(", md)
        self.assertIn("'<h3>' + formatInline(", md)
        self.assertIn("'<h4>' + formatInline(", md)

    def test_numbered_lists_are_rendered(self) -> None:
        md = _extract_function("renderMarkdown")
        self.assertIn("<ol>", md)
        self.assertIn(r"^\d+\. ", md)
        self.assertIn("<li>", md)

    def test_paragraph_markup_is_balanced(self) -> None:
        md = _extract_function("renderMarkdown")
        self.assertIn("'<p>'", md)
        self.assertIn("'</p>'", md)
        self.assertNotIn("'</p><p>'", md)


class ApiContractTests(unittest.TestCase):
    def test_chat_endpoint_and_payload(self) -> None:
        self.assertIn("apiFetch('/api/v1/chat'", HTML)
        self.assertIn("JSON.stringify({ message, top_k: 5 })", HTML)
        self.assertIn("ngrok-skip-browser-warning", HTML)

    def test_bot_answer_defers_evidence_to_panel(self) -> None:
        bot = _extract_function("renderBotAnswer")
        self.assertIn("renderMarkdown(data.answer)", bot)
        self.assertIn("Bằng chứng", bot)
        self.assertIn("bên phải", bot)
        self.assertNotIn("renderEntities(data.entities)", bot)
        self.assertNotIn("renderCitations(data.citations)", bot)

    def test_demo_panel_shell_and_apis(self) -> None:
        for token in (
            'class="demo-layout"',
            'class="demo-panel"',
            "Bằng chứng",
            "Đồ thị",
            "Modules",
            "apiFetch('/api/v1/graph'",
            "apiFetch('/api/v1/modules'",
            "function updateEvidencePanel(",
            "function renderGraph(",
            "function loadModules(",
            "@media (max-width: 960px)",
        ):
            self.assertIn(token, HTML)

    def test_loading_and_error_states_exist(self) -> None:
        self.assertIn("Đang tra cứu", HTML)
        self.assertIn("'loading'", HTML)
        self.assertIn("'error'", HTML)
        self.assertIn("error-label", HTML)
        self.assertIn("btn.disabled = true", HTML)
        self.assertIn("btn.disabled = false", HTML)

    def test_user_message_is_escaped(self) -> None:
        self.assertIn("addMsg('user', escapeHtml(message))", HTML)

    def test_error_message_is_escaped(self) -> None:
        self.assertIn("escapeHtml(String(err.message))", HTML)


class EntityCardSecurityTests(unittest.TestCase):
    def test_entity_fields_are_escaped(self) -> None:
        entities = _extract_function("renderEntities")
        self.assertIn("escapeHtml(entity.type)", entities)
        self.assertIn("escapeHtml(entity.label)", entities)
        self.assertIn("escapeHtml(entity.id)", entities)

    def test_entity_properties_are_never_rendered(self) -> None:
        entities = _extract_function("renderEntities")
        self.assertNotIn("entity.properties", entities)
        self.assertNotIn("properties", entities)

    def test_entity_type_class_comes_from_allowlist(self) -> None:
        entities = _extract_function("renderEntities")
        self.assertIn("ENTITY_TYPE_CLASSES[entity.type]", entities)
        self.assertIn("'type-other'", entities)
        self.assertNotIn("'type-' + entity.type", entities)

    def test_every_entity_type_has_a_class_and_style(self) -> None:
        for entity_type in (
            "Module",
            "Framework",
            "Concept",
            "Standard",
            "Law",
            "Company",
        ):
            self.assertIn(f"{entity_type}:", HTML)
        for type_class in (
            "type-module",
            "type-framework",
            "type-concept",
            "type-standard",
            "type-law",
            "type-company",
        ):
            self.assertIn(f".entity-type.{type_class} {{", HTML)


class RelationChipSecurityTests(unittest.TestCase):
    def test_relation_fields_are_escaped(self) -> None:
        relations = _extract_function("renderRelations")
        self.assertIn("escapeHtml(relation.type)", relations)
        self.assertIn("escapeHtml(relation.label)", relations)


class CitationCardSecurityTests(unittest.TestCase):
    def test_citation_fields_are_escaped(self) -> None:
        citations = _extract_function("renderCitations")
        self.assertIn("escapeHtml(c.module_code)", citations)
        self.assertIn("escapeHtml(c.section)", citations)
        self.assertIn("escapeHtml(c.module_name)", citations)
        self.assertIn("escapeHtml(c.snippet)", citations)

    def test_score_is_numerically_formatted(self) -> None:
        self.assertIn("function formatScore(", HTML)
        score = _extract_function("formatScore")
        self.assertIn("Number.isFinite(value)", score)
        self.assertIn("toFixed(2)", score)
        citations = _extract_function("renderCitations")
        self.assertIn("escapeHtml(formatScore(c.score))", citations)


class MetadataRenderingTests(unittest.TestCase):
    def test_backend_intent_and_fallback_are_escaped(self) -> None:
        meta = _extract_function("renderMeta")
        self.assertIn("escapeHtml(llm)", meta)
        self.assertIn("escapeHtml(intent)", meta)
        self.assertIn("escapeHtml(data.retrieval_backend)", meta)
        self.assertIn("escapeHtml(data.fallback_note)", meta)

    def test_known_intents_have_vietnamese_labels(self) -> None:
        for intent in (
            "module_explain",
            "law_impact",
            "entity_lookup",
            "learning_path",
            "open_qa",
        ):
            self.assertIn(intent, HTML)


class NoUnescapedInterpolationTests(unittest.TestCase):
    def test_every_data_interpolation_is_escaped_or_formatted(self) -> None:
        """Any `data.X`, `entity.X`, `relation.X`, `c.X`, `mod.X`, `section.X`,
        `node.X`, or `citation.X` used in HTML string concatenation must be
        wrapped in escapeHtml (directly or via formatScore, which feeds
        escapeHtml)."""

        script = HTML[HTML.index("<script>") : HTML.index("</script>")]
        pattern = re.compile(
            r"'\s*\+\s*(?!escapeHtml\()(?!formatInline\()(?!renderMarkdown\()"
            r"(?!renderMeta\()(?!renderEntities\()(?!renderRelations\()"
            r"(?!renderCitations\()(?!renderBotAnswer\()(?!formatScore\()"
            r"(data|entity|relation|c|mod|section|node|citation)\.(\w+)"
        )
        offenders = pattern.findall(script)
        self.assertEqual(
            offenders, [], f"unescaped interpolations found: {offenders}"
        )


if __name__ == "__main__":
    unittest.main()
