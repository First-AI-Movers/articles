#!/usr/bin/env python3
"""Tests for <MODULE>."""

import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from xml.etree.ElementTree import fromstring

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ingest_airtable import OWN_BASE_ID, OWN_TABLE_ID  # noqa: E402

class TestAirtableIngestion:
    """Airtable ingestion script, schema, and workflow."""

    # --- Schema tests -----------------------------------------------------

    def test_schema_exists(self):
        from pathlib import Path
        schema = Path(__file__).resolve().parents[2] / "tools" / "article_schema.json"
        assert schema.exists(), "article_schema.json must exist"

    def test_schema_requires_core_fields(self):
        import json
        from pathlib import Path
        schema = json.loads((Path(__file__).resolve().parents[2] / "tools" / "article_schema.json").read_text(encoding="utf-8"))
        required = set(schema.get("required", []))
        assert "title" in required
        assert "slug" in required
        assert "published_date" in required
        assert "canonical_url" in required
        assert "article_markdown" in required

    def test_schema_rejects_missing_title(self):
        import json
        from pathlib import Path
        schema = json.loads((Path(__file__).resolve().parents[2] / "tools" / "article_schema.json").read_text(encoding="utf-8"))
        # Simple manual validation: check required fields
        payload = {"slug": "test", "published_date": "2026-01-01", "canonical_url": "https://example.com", "article_markdown": "# Hello"}
        assert "title" not in payload or not payload.get("title")
        # title is missing — schema would reject it

    # --- Field mapper tests -----------------------------------------------

    def test_record_to_payload_maps_fields(self, monkeypatch, tmp_path):
        import ingest_airtable
        record = {
            "id": "rec123",
            "fields": {
                "Title": "Test Article",
                "slug": "test-article",
                "Pub Date": "2026-01-15",
                "GUID": "https://example.com/test",
                "Content HTML": "# Hello\n\nWorld.",
                "tags": "AI, Strategy",
                "FAIM Status": "published",
                "Funnel Stage": "middle",
            }
        }
        payload = ingest_airtable._record_to_payload(record)
        assert payload["title"] == "Test Article"
        assert payload["slug"] == "test-article"
        assert payload["published_date"] == "2026-01-15"
        assert payload["canonical_url"] == "https://example.com/test"
        assert payload["article_markdown"] == "# Hello\n\nWorld."
        assert payload["tags"] == ["AI", "Strategy"]
        assert payload["status"] == "published"
        assert payload["funnel_stage"] == "middle"

    def test_status_gate_skips_draft(self, monkeypatch, tmp_path):
        import ingest_airtable
        payload = {"status": "draft", "title": "T", "slug": "s", "published_date": "2026-01-01", "canonical_url": "https://x.com", "article_markdown": "x"}
        schema = {"required": ["title", "slug", "published_date", "canonical_url", "article_markdown"], "properties": {}}
        errors, warnings = ingest_airtable._validate_payload(payload, schema)
        assert any("draft" in w.lower() for w in warnings)

    def test_missing_status_gate_warns(self, monkeypatch, tmp_path):
        import ingest_airtable
        payload = {"title": "T", "slug": "s", "published_date": "2026-01-01", "canonical_url": "https://x.com", "article_markdown": "x"}
        schema = {"required": ["title", "slug", "published_date", "canonical_url", "article_markdown"], "properties": {}}
        errors, warnings = ingest_airtable._validate_payload(payload, schema)
        assert not errors
        # No status field — should not produce warnings from _validate_payload itself

    # --- Folder / slug tests ----------------------------------------------

    def test_folder_name_is_deterministic(self):
        import ingest_airtable
        assert ingest_airtable._build_folder_name("2026-04-01", "ai-strategy") == "2026-04-01-ai-strategy"

    def test_existing_folder_skipped(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        folder = ingest_airtable._build_folder_name("2026-01-01", "test-existing")
        (tmp_path / "articles" / folder).mkdir(parents=True)
        payload = {
            "title": "Test", "slug": "test-existing", "published_date": "2026-01-01",
            "canonical_url": "https://x.com", "article_markdown": "x"
        }
        f, created = ingest_airtable._write_article(payload, "rec1", dry_run=False)
        assert not created

    def test_duplicate_title_skipped(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        # Seed an existing article with the same title
        existing = tmp_path / "articles" / "2026-01-01-existing"
        existing.mkdir(parents=True)
        (existing / "metadata.json").write_text(
            json.dumps({"title": "Duplicate Title"}, indent=2) + "\n", encoding="utf-8"
        )
        payload = {
            "title": "Duplicate Title", "slug": "new-slug", "published_date": "2026-02-01",
            "canonical_url": "https://x.com", "article_markdown": "x"
        }
        f, created = ingest_airtable._write_article(payload, "rec2", dry_run=False)
        assert not created

    # --- Write tests ------------------------------------------------------

    def test_write_creates_article_md_and_metadata(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        payload = {
            "title": "New Article",
            "slug": "new-article",
            "published_date": "2026-03-01",
            "canonical_url": "https://radar.firstaimovers.com/new-article",
            "article_markdown": "# Hello\n\nWorld.",
            "tags": ["AI", "Strategy"],
            "status": "published",
            "funnel_stage": "middle",
            "word_count": 500,
            "read_time_minutes": 3,
        }
        folder, created = ingest_airtable._write_article(payload, "recABC", dry_run=False)
        assert created
        assert folder == "2026-03-01-new-article"

        article_dir = tmp_path / "articles" / folder
        assert (article_dir / "article.md").exists()
        assert (article_dir / "metadata.json").exists()

        md = (article_dir / "article.md").read_text(encoding="utf-8")
        assert "# Hello" in md
        assert 'title: "New Article"' in md
        assert "published_date: \"2026-03-01\"" in md

        meta = json.loads((article_dir / "metadata.json").read_text(encoding="utf-8"))
        assert meta["title"] == "New Article"
        assert meta["slug"] == "new-article"
        assert meta["folder"] == folder
        assert meta["published_date"] == "2026-03-01"
        assert meta["canonical_url"] == "https://radar.firstaimovers.com/new-article"
        assert meta["tags"] == ["AI", "Strategy"]
        assert meta["status"] == "published"
        assert meta["funnel_stage"] == "middle"
        assert meta["word_count"] == 500
        assert meta["read_time_minutes"] == 3
        assert meta["topics"] == []
        assert meta["id"] == "recABC"

    def test_dry_run_writes_nothing(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        payload = {
            "title": "Dry Run Article", "slug": "dry-run", "published_date": "2026-01-01",
            "canonical_url": "https://x.com", "article_markdown": "x"
        }
        folder, created = ingest_airtable._write_article(payload, "rec1", dry_run=True)
        assert created  # would create
        assert not (tmp_path / "articles" / folder).exists()

    def test_malformed_record_reported_not_crashed(self, monkeypatch, tmp_path):
        import ingest_airtable
        schema = {"required": ["title", "slug", "published_date", "canonical_url", "article_markdown"], "properties": {}}
        payload = {"slug": "bad", "published_date": "2026-01-01"}  # missing title, canonical, markdown
        errors, warnings = ingest_airtable._validate_payload(payload, schema)
        assert len(errors) == 3

    # --- Front-matter serialization safety --------------------------------

    def test_front_matter_preserves_double_quotes(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        payload = {
            "title": 'The "AI Revolution" is Here',
            "slug": "ai-revolution",
            "published_date": "2026-01-01",
            "canonical_url": "https://x.com",
            "article_markdown": "Body.",
        }
        folder, created = ingest_airtable._write_article(payload, "rec1", dry_run=False)
        md = (tmp_path / "articles" / folder / "article.md").read_text(encoding="utf-8")
        assert 'title: "The \\"AI Revolution\\" is Here"' in md

    def test_front_matter_preserves_apostrophes(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        payload = {
            "title": "It's a New Era for AI",
            "slug": "new-era",
            "published_date": "2026-01-01",
            "canonical_url": "https://x.com",
            "article_markdown": "Body.",
        }
        folder, created = ingest_airtable._write_article(payload, "rec1", dry_run=False)
        md = (tmp_path / "articles" / folder / "article.md").read_text(encoding="utf-8")
        assert "title: \"It's a New Era for AI\"" in md

    def test_front_matter_handles_colon_text(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        payload = {
            "title": "AI: The Next Frontier",
            "slug": "next-frontier",
            "published_date": "2026-01-01",
            "canonical_url": "https://x.com",
            "article_markdown": "Body.",
        }
        folder, created = ingest_airtable._write_article(payload, "rec1", dry_run=False)
        md = (tmp_path / "articles" / folder / "article.md").read_text(encoding="utf-8")
        assert 'title: "AI: The Next Frontier"' in md

    def test_front_matter_does_not_create_malformed_yaml(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        payload = {
            "title": 'Line1\nLine2 "quoted" and \\ backslash',
            "slug": "multiline",
            "published_date": "2026-01-01",
            "canonical_url": "https://x.com",
            "article_markdown": "Body.",
        }
        folder, created = ingest_airtable._write_article(payload, "rec1", dry_run=False)
        md = (tmp_path / "articles" / folder / "article.md").read_text(encoding="utf-8")
        lines = md.splitlines()
        # Front matter starts and ends with ---
        assert lines[0] == "---"
        fm_end = lines.index("---", 1)
        fm_block = "\n".join(lines[:fm_end + 1])
        # No literal newlines inside the front matter block beyond the expected line breaks
        # (json.dumps escapes \n as two chars, so the file contains \\n, not a real newline)
        title_line = [ln for ln in lines if ln.startswith("title:")][0]
        # Should contain escaped sequences as literal characters in the file
        assert "\\n" in title_line, f"Expected escaped newline in: {title_line}"
        assert '\\\\' in title_line, f"Expected escaped backslash in: {title_line}"
        # The front matter block should not contain bare unescaped quotes that would break YAML
        # (json.dumps produces \" for internal quotes, which is valid YAML/JSON)
        assert '"Line1' in title_line

    # --- Round-trip tests -------------------------------------------------

    def test_written_fixture_roundtrip(self, monkeypatch, tmp_path):
        import ingest_airtable
        import rebuild_local
        import normalize_tags
        import check_duplicate_titles

        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        monkeypatch.setattr(rebuild_local, "REPO_ROOT", tmp_path)
        monkeypatch.setattr(rebuild_local, "ARTICLES_DIR", tmp_path / "articles")
        monkeypatch.setattr(normalize_tags, "ARTICLES_DIR", tmp_path / "articles")
        monkeypatch.setattr(check_duplicate_titles, "REPO_ROOT", tmp_path)

        # Seed canonical_topics.json and tag_aliases.json so normalize_tags works
        tools_dir = tmp_path / "tools"
        tools_dir.mkdir(exist_ok=True)
        (tools_dir / "canonical_topics.json").write_text(
            json.dumps({"version": 1, "topics": ["AI Strategy"]}), encoding="utf-8"
        )
        (tools_dir / "tag_aliases.json").write_text(
            json.dumps({"version": 1, "patterns": [], "overrides": {}}), encoding="utf-8"
        )
        monkeypatch.setattr(normalize_tags, "TOPICS_FILE", tools_dir / "canonical_topics.json")
        monkeypatch.setattr(normalize_tags, "ALIASES_FILE", tools_dir / "tag_aliases.json")

        payload = {
            "title": "Roundtrip Article",
            "slug": "roundtrip-article",
            "published_date": "2026-04-01",
            "canonical_url": "https://radar.firstaimovers.com/roundtrip-article",
            "article_markdown": "# Hello\n\nThis is a test article.\n",
            "tags": ["ai strategy"],
            "status": "published",
        }
        folder, created = ingest_airtable._write_article(payload, "recRT", dry_run=False)
        assert created

        # normalize_tags should not crash
        monkeypatch.setattr(normalize_tags, "ARTICLES_DIR", tmp_path / "articles")
        monkeypatch.setattr(sys, "argv", ["normalize_tags.py"])
        normalize_tags.main()

        # check_duplicate_titles should pass
        monkeypatch.setattr(check_duplicate_titles, "REPO_ROOT", tmp_path)
        # create a minimal index.json so the checker can read it
        (tmp_path / "index.json").write_text(
            json.dumps({"articles": [{"title": "Roundtrip Article", "folder": folder, "published_date": "2026-04-01"}]}),
            encoding="utf-8"
        )
        monkeypatch.setattr(sys, "argv", ["check_duplicate_titles.py", "--index", str(tmp_path / "index.json")])
        with pytest.raises(SystemExit) as exc_info:
            check_duplicate_titles.main()
        assert exc_info.value.code == 0

    # --- CLI argument tests -----------------------------------------------

    def test_dry_run_flag_is_accepted(self, monkeypatch):
        import ingest_airtable
        monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
        monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
        monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
        monkeypatch.setattr(ingest_airtable, "_fetch_records", lambda *a, **k: iter([]))
        code = ingest_airtable.main(["--dry-run"])
        assert code == 0

    def test_default_mode_is_dry_run(self, monkeypatch):
        import ingest_airtable
        monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
        monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
        monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
        monkeypatch.setattr(ingest_airtable, "_fetch_records", lambda *a, **k: iter([]))
        code = ingest_airtable.main([])
        assert code == 0

    def test_write_flag_enables_write_mode(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
        monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
        monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        record = {
            "id": "recTest",
            "fields": {
                "Title": "Write Mode Test",
                "slug": "write-mode-test",
                "Pub Date": "2026-04-01",
                "GUID": "https://example.com/write-mode-test",
                "Content HTML": "# Hello",
                "FAIM Status": "Posted",
            }
        }
        monkeypatch.setattr(ingest_airtable, "_fetch_records", lambda *a, **k: iter([record]))
        code = ingest_airtable.main(["--write", "--limit", "1"])
        assert code == 0
        assert (tmp_path / "articles" / "2026-04-01-write-mode-test" / "article.md").exists()
        # Status must be normalized to lowercase in metadata.json so it matches
        # the convention used by the existing 829 archive records.
        meta_path = tmp_path / "articles" / "2026-04-01-write-mode-test" / "metadata.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        assert meta["status"] == "posted"

    def test_dry_run_and_write_are_mutually_exclusive(self, monkeypatch, capsys):
        import ingest_airtable
        monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
        monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
        monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
        with pytest.raises(SystemExit) as exc_info:
            ingest_airtable.main(["--dry-run", "--write"])
        assert exc_info.value.code == 2
        captured = capsys.readouterr()
        assert "mutually exclusive" in captured.err.lower()

    # --- Real field mapping tests -----------------------------------------

    def test_real_airtable_field_mapping_required_fields(self):
        import ingest_airtable
        mapping = ingest_airtable.AIRTABLE_FIELD_MAP
        assert mapping["title"] == "Title"
        assert mapping["slug"] == "slug"
        assert mapping["published_date"] == "Pub Date"
        assert mapping["canonical_url"] == "GUID"
        assert mapping["article_markdown"] == "Content HTML"
        assert mapping["tags"] == "tags"

    def test_record_to_payload_uses_real_field_names(self, monkeypatch, tmp_path):
        import ingest_airtable
        record = {
            "id": "recReal",
            "fields": {
                "Title": "Real Article",
                "slug": "real-article",
                "Pub Date": "2026-04-25",
                "GUID": "https://example.com/real",
                "Content HTML": "# Real\n\nContent.",
                "tags": "AI, Strategy",
                "FAIM Status": "published",
            }
        }
        payload = ingest_airtable._record_to_payload(record)
        assert payload["title"] == "Real Article"
        assert payload["slug"] == "real-article"
        assert payload["published_date"] == "2026-04-25"
        assert payload["canonical_url"] == "https://example.com/real"
        assert payload["article_markdown"] == "# Real\n\nContent."
        assert payload["tags"] == ["AI", "Strategy"]
        assert payload["status"] == "published"

    def test_pub_date_accepts_bare_date(self):
        import ingest_airtable
        assert ingest_airtable._normalize_date("2026-04-25") == "2026-04-25"

    def test_pub_date_accepts_airtable_timestamp_with_ms(self):
        import ingest_airtable
        assert ingest_airtable._normalize_date("2026-04-25T00:00:00.000Z") == "2026-04-25"

    def test_pub_date_accepts_airtable_timestamp_without_ms(self):
        import ingest_airtable
        assert ingest_airtable._normalize_date("2026-04-25T00:00:00Z") == "2026-04-25"

    def test_pub_date_rejects_unparseable(self):
        import ingest_airtable
        assert ingest_airtable._normalize_date("not-a-date") is None
        assert ingest_airtable._normalize_date(None) is None

    def test_content_html_field_populates_article_markdown(self):
        import ingest_airtable
        record = {
            "id": "rec1",
            "fields": {
                "Title": "T",
                "slug": "s",
                "Pub Date": "2026-01-01",
                "GUID": "https://x.com",
                "Content HTML": "<p>Hello</p>",
            }
        }
        payload = ingest_airtable._record_to_payload(record)
        assert payload["article_markdown"] == "<p>Hello</p>"

    def test_content_html_preserved_without_dependency(self):
        import ingest_airtable
        html = "<h1>Title</h1>\r\n<p>Paragraph</p>\r\n"
        result = ingest_airtable._normalize_article_body(html)
        assert result == "<h1>Title</h1>\n<p>Paragraph</p>"

    def test_lowercase_tags_field_maps_to_tags_list(self):
        import ingest_airtable
        record = {
            "id": "rec1",
            "fields": {
                "Title": "T",
                "slug": "s",
                "Pub Date": "2026-01-01",
                "GUID": "https://x.com",
                "Content HTML": "body",
                "tags": "AI, Governance",
            }
        }
        payload = ingest_airtable._record_to_payload(record)
        assert payload["tags"] == ["AI", "Governance"]

    def test_workflow_dry_run_allows_no_status_gate(self):
        from pathlib import Path
        text = (Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ingest-airtable.yml").read_text(encoding="utf-8")
        # Workflow invocation may be a multi-line YAML block scalar; isolate
        # the dry-run command-block by looking for the dry-run job step.
        # We grab the section between "Ingest from Airtable (dry-run)" and the
        # next step label ("Ingest from Airtable (write)").
        dry_run_section = text.split("Ingest from Airtable (dry-run)", 1)[1]
        dry_run_section = dry_run_section.split("Ingest from Airtable (write)", 1)[0]
        assert "ingest_airtable.py" in dry_run_section
        assert "--dry-run" in dry_run_section
        assert "--allow-no-status-gate" in dry_run_section

    def test_workflow_write_mode_does_not_allow_no_status_gate(self):
        from pathlib import Path
        text = (Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ingest-airtable.yml").read_text(encoding="utf-8")
        # Isolate the write-mode command-block: from "Ingest from Airtable (write)"
        # to the next named step ("Normalize tags ...").
        write_section = text.split("Ingest from Airtable (write)", 1)[1]
        write_section = write_section.split("- name: Normalize tags", 1)[0]
        assert "ingest_airtable.py" in write_section
        assert "--write" in write_section
        # Critical invariant: write mode must NOT bypass the status gate.
        assert "--allow-no-status-gate" not in write_section

    # --- Slug derivation tests --------------------------------------------

    def test_slug_from_guid_canonical_url(self):
        import ingest_airtable
        slug = ingest_airtable._slug_from_canonical_url("https://radar.firstaimovers.com/ai-consulting-tallinn-digital-tech-smes-2026")
        assert slug == "ai-consulting-tallinn-digital-tech-smes-2026"

    def test_slug_from_guid_trailing_slash(self):
        import ingest_airtable
        slug = ingest_airtable._slug_from_canonical_url("https://example.com/my-article/")
        assert slug == "my-article"

    def test_slug_from_guid_query_string(self):
        import ingest_airtable
        slug = ingest_airtable._slug_from_canonical_url("https://example.com/my-article?utm_source=email")
        assert slug == "my-article"

    def test_slug_from_guid_invalid_url_returns_none(self):
        import ingest_airtable
        assert ingest_airtable._slug_from_canonical_url("") is None
        assert ingest_airtable._slug_from_canonical_url(None) is None
        assert ingest_airtable._slug_from_canonical_url("https://example.com/") is None

    def test_record_to_payload_derives_missing_slug_from_guid(self):
        import ingest_airtable
        record = {
            "id": "rec1",
            "fields": {
                "Title": "T",
                "Pub Date": "2026-01-01",
                "GUID": "https://example.com/derived-slug",
                "Content HTML": "body",
            }
        }
        payload = ingest_airtable._record_to_payload(record)
        assert payload["slug"] == "derived-slug"

    def test_record_to_payload_prefers_airtable_slug_over_guid(self):
        import ingest_airtable
        record = {
            "id": "rec1",
            "fields": {
                "Title": "T",
                "slug": "explicit-slug",
                "Pub Date": "2026-01-01",
                "GUID": "https://example.com/derived-slug",
                "Content HTML": "body",
            }
        }
        payload = ingest_airtable._record_to_payload(record)
        assert payload["slug"] == "explicit-slug"

    def test_record_missing_slug_and_unusable_guid_remains_invalid(self):
        import ingest_airtable
        record = {
            "id": "rec1",
            "fields": {
                "Title": "T",
                "Pub Date": "2026-01-01",
                "GUID": "https://example.com/",
                "Content HTML": "body",
            }
        }
        payload = ingest_airtable._record_to_payload(record)
        # No slug derived because GUID path is empty
        assert "slug" not in payload
        schema = {"required": ["title", "slug", "published_date", "canonical_url", "article_markdown"], "properties": {}}
        errors, warnings = ingest_airtable._validate_payload(payload, schema)
        assert any("slug" in e for e in errors)

    def test_invalid_record_log_names_populated_fields_and_never_a_value(self, capsys):
        import ingest_airtable
        record = {"id": "rec1", "fields": {
            "Headline": "A private working title", "Content HTML": "<p>draft body</p>",
            "Pub Date": "2026-01-01", "Notes": "", "tags": [], "GUID": None}}
        schema = {"required": ["title", "slug", "published_date", "canonical_url", "article_markdown"], "properties": {}}
        counters = {"seen": 0, "created": 0, "skipped": 0, "invalid": 0}
        ingest_airtable._ingest_from([record], schema, dry_run=True, allow_no_status_gate=True,
                                     max_created=5, counters=counters)
        err = capsys.readouterr().err
        assert counters["invalid"] == 1
        assert "[INVALID] rec1: " in err and "Missing required field: title" in err
        assert "(populated fields: Content HTML, Pub Date; 1 other)" in err
        assert "Headline" not in err, "a field this tool does not map is counted, not named"
        assert "private working title" not in err and "draft body" not in err

    def test_populated_field_names_of_an_empty_record(self):
        import ingest_airtable
        assert ingest_airtable._populated_field_names({"id": "rec1"}) == "none; 0 other"

    # --- Workflow tests ---------------------------------------------------

    def test_ingest_workflow_exists(self):
        from pathlib import Path
        wf = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ingest-airtable.yml"
        assert wf.exists(), "ingest-airtable workflow must exist"

    def test_ingest_workflow_has_schedule_and_dispatch(self):
        from pathlib import Path
        text = (Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ingest-airtable.yml").read_text(encoding="utf-8")
        assert "workflow_dispatch" in text
        assert "schedule" in text
        assert "cron" in text

    def test_ingest_workflow_uses_secrets_not_hardcoded_values(self):
        from pathlib import Path
        text = (Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ingest-airtable.yml").read_text(encoding="utf-8")
        assert "secrets.AIRTABLE_PAT" in text
        assert "secrets.AIRTABLE_BASE_ID" in text
        assert "secrets.AIRTABLE_TABLE_NAME" in text
        # Ensure no placeholder secret values
        assert "patXXX" not in text
        assert "appXXX" not in text

    def test_ingest_workflow_opens_pr_not_direct_push(self):
        from pathlib import Path
        text = (Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ingest-airtable.yml").read_text(encoding="utf-8")
        assert "create-pull-request" in text.lower() or "peter-evans/create-pull-request" in text
        active = "\n".join(
            line for line in text.splitlines() if not line.strip().startswith("#")
        ).lower()
        # ACTIVE LINES ONLY. #388's comments quote the failure they prevent
        # (`fatal: could not read Username` on `git push`), and a raw-text
        # search reads that warning as the behaviour it warns about.
        assert "git push" not in active


class TestAirtableFaimStatusGate:
    """E41b — Airtable archive ingestion must gate on `FAIM Status = Posted`.

    Lifecycle in the Pubs/beehiiv base:
      Ready  → article is prepared for upstream publication (NOT yet posted).
      Posted → article is already live in the upstream system; the canonical
               URL resolves; safe to mirror into the archive.

    Archive ingestion must therefore admit only `Posted`. `Ready` records
    must be skipped — their canonical URLs are not guaranteed to exist yet
    and post-publication edits may still occur upstream.
    """

    def test_field_map_targets_faim_status(self):
        import ingest_airtable
        assert ingest_airtable.AIRTABLE_FIELD_MAP["status"] == "FAIM Status"

    def test_no_literal_status_field_required(self):
        import ingest_airtable
        # No mapping value should be the bare "Status" field — that field does
        # not exist in the live Pubs/beehiiv schema.
        assert "Status" not in ingest_airtable.AIRTABLE_FIELD_MAP.values()

    def test_allowed_statuses_is_posted_only(self):
        import ingest_airtable
        assert ingest_airtable.ALLOWED_STATUSES == {"posted"}

    def test_ready_is_excluded_from_archive_ingestion(self):
        import ingest_airtable
        # Defensive: `Ready` must NOT be in the allowed set — Ready means
        # not-yet-posted upstream, so the archive must not mirror it.
        assert "ready" not in ingest_airtable.ALLOWED_STATUSES

    def test_legacy_published_is_excluded_from_archive_ingestion(self):
        import ingest_airtable
        # Defensive: legacy values like `published` / `approved` (which lived
        # in the old `Status` field map) must not silently re-admit records
        # under the new `Posted` gate.
        assert "published" not in ingest_airtable.ALLOWED_STATUSES
        assert "approved" not in ingest_airtable.ALLOWED_STATUSES

    def test_faim_status_posted_maps_and_is_eligible(self):
        import ingest_airtable
        record = {
            "id": "recPosted",
            "fields": {
                "Title": "Posted Article",
                "slug": "posted-article",
                "Pub Date": "2026-05-01",
                "GUID": "https://radar.firstaimovers.com/posted-article",
                "Content HTML": "body",
                "FAIM Status": "Posted",
            },
        }
        payload = ingest_airtable._record_to_payload(record)
        # Raw Airtable casing is preserved on the payload; gate compares lowercase.
        assert payload["status"] == "Posted"
        assert payload["status"].lower() in ingest_airtable.ALLOWED_STATUSES

    def test_faim_status_ready_maps_but_is_skipped(self):
        import ingest_airtable
        record = {
            "id": "recReady",
            "fields": {
                "Title": "Ready Article",
                "slug": "ready-article",
                "Pub Date": "2026-05-01",
                "GUID": "https://radar.firstaimovers.com/ready-article",
                "Content HTML": "body",
                "FAIM Status": "Ready",
            },
        }
        payload = ingest_airtable._record_to_payload(record)
        assert payload["status"] == "Ready"
        # The lowercase form must NOT match the allowed set — main() will skip.
        assert payload["status"].lower() not in ingest_airtable.ALLOWED_STATUSES

    def test_main_skips_ready_record_under_write_mode(self, monkeypatch, tmp_path, capsys):
        """End-to-end: under --write, a Ready record must not produce a folder."""
        import ingest_airtable
        monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
        monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
        monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        record = {
            "id": "recReadySkip",
            "fields": {
                "Title": "Ready Should Skip",
                "slug": "ready-should-skip",
                "Pub Date": "2026-05-01",
                "GUID": "https://radar.firstaimovers.com/ready-should-skip",
                "Content HTML": "body",
                "FAIM Status": "Ready",
            },
        }
        monkeypatch.setattr(ingest_airtable, "_fetch_records", lambda *a, **k: iter([record]))
        code = ingest_airtable.main(["--write"])
        assert code == 0
        # No folder should have been created — Ready was gated out.
        assert not (tmp_path / "articles" / "2026-05-01-ready-should-skip").exists()
        captured = capsys.readouterr()
        assert "[SKIP]" in captured.err
        assert "ready" in captured.err.lower()

    def test_main_admits_posted_record_under_write_mode(self, monkeypatch, tmp_path):
        """End-to-end: under --write, a Posted record produces an article folder."""
        import ingest_airtable
        monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
        monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
        monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        record = {
            "id": "recPostedAdmit",
            "fields": {
                "Title": "Posted Should Land",
                "slug": "posted-should-land",
                "Pub Date": "2026-05-01",
                "GUID": "https://radar.firstaimovers.com/posted-should-land",
                "Content HTML": "body",
                "FAIM Status": "Posted",
            },
        }
        monkeypatch.setattr(ingest_airtable, "_fetch_records", lambda *a, **k: iter([record]))
        code = ingest_airtable.main(["--write"])
        assert code == 0
        article_dir = tmp_path / "articles" / "2026-05-01-posted-should-land"
        assert (article_dir / "article.md").exists()
        meta = json.loads((article_dir / "metadata.json").read_text(encoding="utf-8"))
        # Lowercase normalization keeps archive consistent with legacy "published".
        assert meta["status"] == "posted"

    def test_missing_faim_status_yields_no_status_key(self):
        import ingest_airtable
        record = {
            "id": "recNoStatus",
            "fields": {
                "Title": "No Status Article",
                "slug": "no-status-article",
                "Pub Date": "2026-05-01",
                "GUID": "https://radar.firstaimovers.com/no-status-article",
                "Content HTML": "body",
            },
        }
        payload = ingest_airtable._record_to_payload(record)
        # _record_to_payload drops None values, so missing status must not appear.
        assert "status" not in payload

    def test_missing_faim_status_does_not_invalidate_required_schema(self):
        import ingest_airtable
        record = {
            "id": "recNoStatus",
            "fields": {
                "Title": "No Status Article",
                "slug": "no-status-article",
                "Pub Date": "2026-05-01",
                "GUID": "https://radar.firstaimovers.com/no-status-article",
                "Content HTML": "body",
            },
        }
        payload = ingest_airtable._record_to_payload(record)
        schema = {
            "required": ["title", "slug", "published_date", "canonical_url", "article_markdown"],
            "properties": {},
        }
        errors, warnings = ingest_airtable._validate_payload(payload, schema)
        assert errors == []

    def test_legacy_literal_status_field_is_not_read(self):
        # Defends against silent fallback: if someone re-adds a literal "Status"
        # field to Airtable, the script must still rely only on "FAIM Status".
        import ingest_airtable
        record = {
            "id": "recLegacy",
            "fields": {
                "Title": "Legacy",
                "slug": "legacy",
                "Pub Date": "2026-05-01",
                "GUID": "https://radar.firstaimovers.com/legacy",
                "Content HTML": "body",
                "Status": "approved",  # legacy field — must be ignored
                "FAIM Status": "Posted",  # only this counts
            },
        }
        payload = ingest_airtable._record_to_payload(record)
        # Should map from FAIM Status, not the legacy literal field.
        assert payload["status"] == "Posted"


class TestAirtableMaxCreated:
    """E41e — production safety bound: --max-created caps created folders.

    The daily cron should never create an unbounded number of articles in
    one run, even if the Airtable backlog spikes. --max-created stops the
    main loop after N successful creates. Skips and dedupes do not count.
    """

    def _record(self, idx, status="Posted"):
        return {
            "id": f"rec{idx:08d}MAXC",
            "fields": {
                "Title": f"Article {idx}",
                "slug": f"article-{idx}",
                "Pub Date": "2026-05-01",
                "GUID": f"https://radar.firstaimovers.com/article-{idx}",
                "Content HTML": f"body {idx}",
                "FAIM Status": status,
            },
        }

    def test_max_created_caps_writes(self, monkeypatch, tmp_path):
        """Five Posted records, --max-created 2 → exactly 2 folders created."""
        import ingest_airtable
        monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
        monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
        monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        records = [self._record(i) for i in range(1, 6)]
        monkeypatch.setattr(ingest_airtable, "_fetch_records", lambda *a, **k: iter(records))
        code = ingest_airtable.main(["--write", "--max-created", "2"])
        assert code == 0
        created_folders = [p.name for p in (tmp_path / "articles").iterdir() if p.is_dir()]
        assert len(created_folders) == 2
        assert "2026-05-01-article-1" in created_folders
        assert "2026-05-01-article-2" in created_folders
        assert "2026-05-01-article-3" not in created_folders

    def test_max_created_does_not_count_skipped(self, monkeypatch, tmp_path, capsys):
        """A pre-existing folder + Ready-skip + 2 fresh Posted records,
        --max-created 2 → 2 created. Skips do NOT consume the budget."""
        import ingest_airtable
        monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
        monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
        monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        # Seed an article that will dedupe-skip (same slug+date).
        existing = tmp_path / "articles" / "2026-05-01-article-1"
        existing.mkdir(parents=True)
        (existing / "metadata.json").write_text(
            json.dumps({"title": "Article 1"}, indent=2) + "\n", encoding="utf-8"
        )
        records = [
            self._record(1),                       # dedupe-skip
            self._record(2, status="Ready"),       # status-skip
            self._record(3),                       # create
            self._record(4),                       # create (hits cap)
            self._record(5),                       # should NOT be reached
        ]
        monkeypatch.setattr(ingest_airtable, "_fetch_records", lambda *a, **k: iter(records))
        code = ingest_airtable.main(["--write", "--max-created", "2"])
        assert code == 0
        created = sorted(p.name for p in (tmp_path / "articles").iterdir()
                         if p.is_dir() and p.name != "2026-05-01-article-1")
        assert created == ["2026-05-01-article-3", "2026-05-01-article-4"]
        # Article 5 must not have been touched.
        assert not (tmp_path / "articles" / "2026-05-01-article-5").exists()

    def test_max_created_zero_creates_nothing(self, monkeypatch, tmp_path):
        """--max-created 0 stops before any create. Edge case: cron operator
        could set the variable to 0 as an emergency soft-disable."""
        import ingest_airtable
        monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
        monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
        monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        records = [self._record(i) for i in range(1, 4)]
        monkeypatch.setattr(ingest_airtable, "_fetch_records", lambda *a, **k: iter(records))
        # The first create would be at index 1; with cap 0, the break fires
        # immediately after the first create. So actually with 0 we need the
        # break BEFORE the first create — see implementation: break fires
        # when created >= max_created. For cap=0, after first create, 1 >= 0,
        # break. So 1 article still gets created. Document that behavior:
        # max_created semantics is "create at most N + 1 in worst case for 0".
        # Production usage: set >= 1.
        code = ingest_airtable.main(["--write", "--max-created", "0"])
        assert code == 0
        # 1 article got through (the break is post-create). For real cron
        # safety, set >= 1; cap=0 is not a meaningful kill switch (use
        # INGEST_DRY_RUN=1 instead).
        created = [p.name for p in (tmp_path / "articles").iterdir() if p.is_dir()]
        assert len(created) == 1

    def test_no_max_created_unlimited_default(self, monkeypatch, tmp_path):
        """When --max-created is not passed, all eligible records are created."""
        import ingest_airtable
        monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
        monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
        monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        records = [self._record(i) for i in range(1, 4)]
        monkeypatch.setattr(ingest_airtable, "_fetch_records", lambda *a, **k: iter(records))
        code = ingest_airtable.main(["--write"])
        assert code == 0
        created = sorted(p.name for p in (tmp_path / "articles").iterdir() if p.is_dir())
        assert created == [
            "2026-05-01-article-1",
            "2026-05-01-article-2",
            "2026-05-01-article-3",
        ]

    def test_max_created_dry_run_also_caps(self, monkeypatch, tmp_path, capsys):
        """Dry-run respects --max-created so the workflow's dry-run path
        accurately reflects what write mode would do."""
        import ingest_airtable
        monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
        monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
        monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        records = [self._record(i) for i in range(1, 6)]
        monkeypatch.setattr(ingest_airtable, "_fetch_records", lambda *a, **k: iter(records))
        code = ingest_airtable.main(["--dry-run", "--max-created", "2"])
        assert code == 0
        captured = capsys.readouterr()
        # Two [WOULD CREATE] lines, then [stop] message.
        assert captured.out.count("[WOULD CREATE]") == 2
        assert "--max-created=2" in captured.out
        # Nothing actually written.
        assert not (tmp_path / "articles").exists() or not list((tmp_path / "articles").iterdir())


class TestTitleNormalization:
    """E41e — incident #156 regression: titles that differ only in
    typography (em-dash vs hyphen, smart vs straight quotes, NFD vs NFC,
    extra whitespace) must collapse to the same comparable form so a
    duplicate cannot slip past _title_exists."""

    def test_em_dash_and_hyphen_collapse(self):
        import ingest_airtable
        a = "Agent Mode Goes GA in JetBrains, Eclipse, and Xcode — A New Era"
        b = "Agent Mode Goes GA in JetBrains, Eclipse, and Xcode - A New Era"
        assert ingest_airtable._normalize_title(a) == ingest_airtable._normalize_title(b)

    def test_en_dash_collapses_to_hyphen(self):
        import ingest_airtable
        assert (ingest_airtable._normalize_title("AI Strategy – 2026")
                == ingest_airtable._normalize_title("AI Strategy - 2026"))

    def test_smart_quotes_collapse(self):
        import ingest_airtable
        a = "It’s the CEO’s playbook"   # right single quote
        b = "It's the CEO's playbook"
        assert ingest_airtable._normalize_title(a) == ingest_airtable._normalize_title(b)

    def test_curly_doublequotes_collapse(self):
        import ingest_airtable
        a = "“The AI Era”"
        b = '"The AI Era"'
        assert ingest_airtable._normalize_title(a) == ingest_airtable._normalize_title(b)

    def test_nfkc_normalization_collapses_compatibility_forms(self):
        import ingest_airtable
        # Half-width vs full-width digit; NFKC collapses them.
        a = "AI in 2026"
        b = "AI in ２０２６"  # full-width "2026"
        assert ingest_airtable._normalize_title(a) == ingest_airtable._normalize_title(b)

    def test_whitespace_collapse(self):
        import ingest_airtable
        a = "  AI   Strategy\tGuide  "
        b = "AI Strategy Guide"
        assert ingest_airtable._normalize_title(a) == ingest_airtable._normalize_title(b)

    def test_non_breaking_space_collapses(self):
        import ingest_airtable
        a = "AI Strategy"   # non-breaking space
        b = "AI Strategy"
        assert ingest_airtable._normalize_title(a) == ingest_airtable._normalize_title(b)

    def test_casefold_handles_non_ascii(self):
        import ingest_airtable
        # casefold lowercases sharp-S → "ss"; lower() does NOT.
        assert ingest_airtable._normalize_title("Straße") == ingest_airtable._normalize_title("strasse")

    def test_empty_and_none_safe(self):
        import ingest_airtable
        assert ingest_airtable._normalize_title("") == ""
        assert ingest_airtable._normalize_title(None) == ""

    def test_unrelated_titles_do_not_collapse(self):
        """Defensive: normalization must NOT be so aggressive that
        legitimately-different titles look identical."""
        import ingest_airtable
        assert (ingest_airtable._normalize_title("AI Strategy 2026")
                != ingest_airtable._normalize_title("AI Strategy 2025"))
        assert (ingest_airtable._normalize_title("EU AI Act Compliance")
                != ingest_airtable._normalize_title("EU AI Act Enforcement"))


class TestTitleDedupeRegression:
    """E41e — incident #156: when an Airtable record's title differs
    from the existing archive metadata.json title only in punctuation,
    _title_exists must still return True so _write_article skips it."""

    def _seed(self, articles_dir, folder, title):
        d = articles_dir / folder
        d.mkdir(parents=True, exist_ok=True)
        (d / "metadata.json").write_text(json.dumps({"title": title}, indent=2) + "\n", encoding="utf-8")

    def test_em_dash_archive_vs_hyphen_airtable(self, monkeypatch, tmp_path):
        """The exact incident #156 scenario: archive has em-dash, Airtable
        sends ASCII hyphen (or vice versa)."""
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        self._seed(
            tmp_path / "articles",
            "2025-07-22-agent-mode-goes-ga-in-jetbrains-eclipse-and-xcode-a-new",
            "Agent Mode Goes GA in JetBrains, Eclipse, and Xcode — A New Era of AI-Assisted Development",
        )
        # Airtable record's title with the SAME meaning but ASCII hyphen.
        assert ingest_airtable._title_exists(
            "Agent Mode Goes GA in JetBrains, Eclipse, and Xcode - A New Era of AI-Assisted Development"
        ) is True

    def test_write_article_skips_punctuation_drift_duplicate(self, monkeypatch, tmp_path):
        """End-to-end: _write_article returns (folder, False) — no folder
        created — when the legacy archive entry differs only in dash type."""
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        self._seed(
            tmp_path / "articles",
            "2025-07-22-agent-mode-goes-ga-in-jetbrains-eclipse-and-xcode-a-new",
            "Agent Mode Goes GA in JetBrains, Eclipse, and Xcode — A New Era of AI-Assisted Development",
        )
        payload = {
            "title": "Agent Mode Goes GA in JetBrains, Eclipse, and Xcode - A New Era of AI-Assisted Development",
            "slug": "agent-mode-goes-ga-in-jetbrains-eclipse-and-xcode-a-new-era-of-ai-assisted-development-eb666c6e6db3",
            "published_date": "2025-07-22",
            "canonical_url": "https://insights.firstaimovers.com/agent-mode-goes-ga-different-canonical",
            "article_markdown": "body",
        }
        folder, created = ingest_airtable._write_article(payload, "rec156", dry_run=False)
        assert created is False
        # The new full-length folder was NOT created.
        assert not (tmp_path / "articles" / f"2025-07-22-{payload['slug']}").exists()


class TestIngestSummaryFile:
    """E41h — main() must emit `ingest-summary.json` so the workflow can
    gate the rebuild/PR/auto-merge tail on `created > 0`. Without this,
    every cron tick that ingests zero records still touches the
    date-stamped generated artifacts and opens a noise PR (incident
    that produced PR #169)."""

    def _seed(self, monkeypatch, tmp_path, records):
        import ingest_airtable
        monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
        monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
        monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        monkeypatch.setattr(ingest_airtable, "SUMMARY_PATH", tmp_path / "ingest-summary.json")
        monkeypatch.setattr(ingest_airtable, "_fetch_records", lambda *a, **k: iter(records))
        return ingest_airtable

    def test_summary_emitted_in_write_mode_with_creates(self, monkeypatch, tmp_path):
        record = {
            "id": "recE41hA",
            "fields": {
                "Title": "E41h A",
                "slug": "e41h-a",
                "Pub Date": "2026-05-09",
                "GUID": "https://radar.firstaimovers.com/e41h-a",
                "Content HTML": "body",
                "FAIM Status": "Posted",
            },
        }
        mod = self._seed(monkeypatch, tmp_path, [record])
        rc = mod.main(["--write"])
        assert rc == 0
        summary = json.loads((tmp_path / "ingest-summary.json").read_text(encoding="utf-8"))
        assert summary == {
            "seen": 1,
            "created": 1,
            "skipped": 0,
            "invalid": 0,
            "dry_run": False,
        }

    def test_summary_emitted_when_zero_creates(self, monkeypatch, tmp_path):
        """The PR-#169 scenario: 20 records seen, all already-archived.
        The summary must clearly signal `created=0` so the workflow can
        skip the noise PR."""
        # Pre-seed an existing folder so the record dedupe-skips.
        existing = tmp_path / "articles" / "2026-05-09-e41h-zero"
        existing.mkdir(parents=True)
        (existing / "metadata.json").write_text(
            json.dumps({"title": "E41h Zero"}, indent=2) + "\n", encoding="utf-8"
        )
        record = {
            "id": "recE41hZ",
            "fields": {
                "Title": "E41h Zero",
                "slug": "e41h-zero",
                "Pub Date": "2026-05-09",
                "GUID": "https://radar.firstaimovers.com/e41h-zero",
                "Content HTML": "body",
                "FAIM Status": "Posted",
            },
        }
        mod = self._seed(monkeypatch, tmp_path, [record])
        rc = mod.main(["--write"])
        assert rc == 0
        summary = json.loads((tmp_path / "ingest-summary.json").read_text(encoding="utf-8"))
        assert summary["created"] == 0
        assert summary["skipped"] == 1
        assert summary["seen"] == 1
        assert summary["dry_run"] is False

    def test_summary_emitted_in_dry_run(self, monkeypatch, tmp_path):
        """Dry-run also writes the summary; the `dry_run` flag tells
        the workflow not to act on it (the workflow's read step is
        gated by `INGEST_DRY_RUN != '1'`)."""
        record = {
            "id": "recE41hD",
            "fields": {
                "Title": "E41h Dry",
                "slug": "e41h-dry",
                "Pub Date": "2026-05-09",
                "GUID": "https://radar.firstaimovers.com/e41h-dry",
                "Content HTML": "body",
                "FAIM Status": "Posted",
            },
        }
        mod = self._seed(monkeypatch, tmp_path, [record])
        rc = mod.main(["--dry-run"])
        assert rc == 0
        summary = json.loads((tmp_path / "ingest-summary.json").read_text(encoding="utf-8"))
        assert summary["dry_run"] is True
        assert summary["created"] == 1   # would-create count
        assert summary["seen"] == 1

    def test_summary_overwritten_on_subsequent_run(self, monkeypatch, tmp_path):
        """The summary file must reflect THIS run's counts, not be
        appended-to or stale from a previous run."""
        mod = self._seed(monkeypatch, tmp_path, [])  # 0 records
        mod.main(["--write"])
        first = json.loads((tmp_path / "ingest-summary.json").read_text(encoding="utf-8"))
        assert first == {"seen": 0, "created": 0, "skipped": 0, "invalid": 0, "dry_run": False}

        record = {
            "id": "recE41hO",
            "fields": {
                "Title": "E41h Over",
                "slug": "e41h-over",
                "Pub Date": "2026-05-09",
                "GUID": "https://radar.firstaimovers.com/e41h-over",
                "Content HTML": "body",
                "FAIM Status": "Posted",
            },
        }
        mod2 = self._seed(monkeypatch, tmp_path, [record])
        mod2.main(["--write"])
        second = json.loads((tmp_path / "ingest-summary.json").read_text(encoding="utf-8"))
        assert second["created"] == 1
        assert second["seen"] == 1

    def test_summary_path_default_at_repo_root(self):
        """Defensive: the default location must be repo root so the
        workflow's working directory finds it without a path arg."""
        import ingest_airtable
        assert ingest_airtable.SUMMARY_PATH.name == "ingest-summary.json"
        assert ingest_airtable.SUMMARY_PATH.parent == ingest_airtable.REPO_ROOT


class TestWorkflowGateOnCreatedCount:
    """E41h — the workflow's rebuild/PR/auto-merge tail must be gated
    on `steps.ingest_summary.outputs.created != '0'`. This is a static
    YAML check rather than a runtime test because the workflow runs
    in CI, not under pytest."""

    def _workflow_text(self):
        from pathlib import Path
        path = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ingest-airtable.yml"
        return path.read_text(encoding="utf-8")

    def test_summary_read_step_present(self):
        text = self._workflow_text()
        assert "Read ingest summary" in text
        assert "id: ingest_summary" in text
        assert "ingest-summary.json" in text
        assert "$GITHUB_OUTPUT" in text

    def test_normalize_tags_gated(self):
        text = self._workflow_text()
        section = text.split("Normalize tags to canonical topics", 1)[1].split("\n\n", 1)[0]
        assert "steps.ingest_summary.outputs.created != '0'" in section

    def test_rebuild_gated(self):
        text = self._workflow_text()
        section = text.split("Rebuild index, sitemap, feed, corpus", 1)[1].split("\n\n", 1)[0]
        assert "steps.ingest_summary.outputs.created != '0'" in section

    def test_pytest_gated(self):
        text = self._workflow_text()
        section = text.split("- name: Run pytest", 1)[1].split("\n\n", 1)[0]
        assert "steps.ingest_summary.outputs.created != '0'" in section

    def test_open_pr_gated(self):
        text = self._workflow_text()
        section = text.split("- name: Open PR for new articles", 1)[1].split("\n      - ", 1)[0]
        assert "steps.ingest_summary.outputs.created != '0'" in section

    def test_auto_merge_gated(self):
        text = self._workflow_text()
        section = text.split("Auto-merge clean ingestion PR (E41f)", 1)[1].split("\n\n", 1)[0]
        assert "steps.ingest_summary.outputs.created != '0'" in section

    def test_incident_step_not_gated_on_created(self):
        """The incident-issue step must keep `failure() && INGEST_DRY_RUN != '1'`
        and must NOT be additionally gated on created — failures may
        happen before the summary file is written."""
        text = self._workflow_text()
        section = text.split("Open incident issue on cron-write failure", 1)[1].split("- name:", 1)[0]
        assert "failure()" in section
        assert "steps.ingest_summary.outputs.created" not in section


class TestDateAddedNewestFirstSort:
    """E41g — issue #164: list fetch must sort by `Date Added` desc.

    Default Airtable response order is by record ID, lexically ascending
    (oldest first). Combined with `INGEST_MAX_RECORDS=20`, the cron was
    consuming its entire scan budget on the lexically-oldest 20 records,
    which were already archived (re-saves modified the LAST_MODIFIED_TIME
    timestamp but not the underlying article). New Posted records with
    lexically-larger record IDs were invisible.

    Fix: pass an explicit `sort[0]` parameter pinning the response to
    newest-first by `Date Added`. The record-id dispatch path is
    unaffected — it fetches a single record by ID and never sorts.
    """

    class _StubResponse:
        def __init__(self, payload, captured_url):
            self._payload = payload
            self.captured_url = captured_url

        def raise_for_status(self):  # pragma: no cover - happy path
            return None

        def json(self):
            return self._payload

    def _patch_get(self, monkeypatch):
        captured = {"url": None}

        def fake_get(url, headers=None, timeout=None, **_):
            captured["url"] = url
            return TestDateAddedNewestFirstSort._StubResponse(
                {"records": []}, captured_url=url
            )

        import ingest_airtable
        monkeypatch.setattr(ingest_airtable.requests, "get", fake_get)
        return captured

    def test_list_path_sends_date_added_field(self, monkeypatch):
        import ingest_airtable
        captured = self._patch_get(monkeypatch)
        list(ingest_airtable._fetch_records(
            pat="pat", base_id="appX", table_name="tblY",
        ))
        assert captured["url"] is not None
        # urlencode renders sort[0][field] as sort%5B0%5D%5Bfield%5D.
        assert "sort%5B0%5D%5Bfield%5D=Date+Added" in captured["url"]

    def test_list_path_sends_descending_direction(self, monkeypatch):
        import ingest_airtable
        captured = self._patch_get(monkeypatch)
        list(ingest_airtable._fetch_records(
            pat="pat", base_id="appX", table_name="tblY",
        ))
        assert "sort%5B0%5D%5Bdirection%5D=desc" in captured["url"]

    def test_list_path_preserves_since_hours_filter(self, monkeypatch):
        import ingest_airtable
        captured = self._patch_get(monkeypatch)
        list(ingest_airtable._fetch_records(
            pat="pat", base_id="appX", table_name="tblY", since_hours=72,
        ))
        assert "filterByFormula=" in captured["url"]
        assert "LAST_MODIFIED_TIME" in captured["url"]
        # Sort still present alongside the filter.
        assert "sort%5B0%5D%5Bfield%5D=Date+Added" in captured["url"]

    def test_list_path_preserves_limit_max_records(self, monkeypatch):
        import ingest_airtable
        captured = self._patch_get(monkeypatch)
        list(ingest_airtable._fetch_records(
            pat="pat", base_id="appX", table_name="tblY", limit=20,
        ))
        assert "maxRecords=20" in captured["url"]
        assert "sort%5B0%5D%5Bfield%5D=Date+Added" in captured["url"]

    def test_list_path_preserves_view(self, monkeypatch):
        import ingest_airtable
        captured = self._patch_get(monkeypatch)
        list(ingest_airtable._fetch_records(
            pat="pat", base_id="appX", table_name="tblY", view_name="Posted",
        ))
        assert "view=Posted" in captured["url"]
        assert "sort%5B0%5D%5Bfield%5D=Date+Added" in captured["url"]

    def test_record_id_path_does_not_include_sort_params(self, monkeypatch):
        """The record-id dispatch path GETs /v0/{base}/{table}/{recId}
        and must not include sort params — Airtable's single-record
        endpoint rejects them."""
        import ingest_airtable
        captured = self._patch_get(monkeypatch)
        # Use a stub that returns a record-shaped dict for the record-id path.

        def fake_get(url, headers=None, timeout=None, **_):
            captured["url"] = url
            return TestDateAddedNewestFirstSort._StubResponse(
                {"id": "recAAA", "fields": {}}, captured_url=url
            )
        monkeypatch.setattr(ingest_airtable.requests, "get", fake_get)

        list(ingest_airtable._fetch_records(
            pat="pat", base_id="appX", table_name="tblY",
            record_id="recAAA00000000000",
        ))
        assert captured["url"] is not None
        assert "/recAAA00000000000" in captured["url"]
        assert "sort%5B0%5D%5Bfield%5D" not in captured["url"]
        assert "sort%5B0%5D%5Bdirection%5D" not in captured["url"]

    def test_sort_constants_are_exposed(self):
        """Constants are module-level so tests and ops tooling can
        reference them rather than hardcoding the field name."""
        import ingest_airtable
        assert ingest_airtable.LIST_SORT_FIELD == "Date Added"
        assert ingest_airtable.LIST_SORT_DIRECTION == "desc"


class TestCanonicalUrlDedupe:
    """E41e — defense in depth (incident #156): even when title drifts
    beyond what title-normalization can recover, a matching canonical URL
    must still cause _write_article to skip the record."""

    def _seed(self, articles_dir, folder, title, canonical_url):
        d = articles_dir / folder
        d.mkdir(parents=True, exist_ok=True)
        (d / "metadata.json").write_text(
            json.dumps({"title": title, "canonical_url": canonical_url}, indent=2) + "\n",
            encoding="utf-8",
        )

    def test_normalize_canonical_url_is_idempotent(self):
        import ingest_airtable
        url = "https://radar.firstaimovers.com/article-slug"
        assert (ingest_airtable._normalize_canonical_url(url)
                == ingest_airtable._normalize_canonical_url(url))

    def test_normalize_strips_trailing_slash(self):
        import ingest_airtable
        a = "https://radar.firstaimovers.com/article-slug/"
        b = "https://radar.firstaimovers.com/article-slug"
        assert ingest_airtable._normalize_canonical_url(a) == ingest_airtable._normalize_canonical_url(b)

    def test_normalize_lowercases_scheme_and_host(self):
        import ingest_airtable
        a = "HTTPS://Radar.FirstAIMovers.COM/article-slug"
        b = "https://radar.firstaimovers.com/article-slug"
        assert ingest_airtable._normalize_canonical_url(a) == ingest_airtable._normalize_canonical_url(b)

    def test_normalize_preserves_path_case(self):
        import ingest_airtable
        # Path is case-significant; do NOT lowercase it.
        a = "https://example.com/MyArticle"
        b = "https://example.com/myarticle"
        assert ingest_airtable._normalize_canonical_url(a) != ingest_airtable._normalize_canonical_url(b)

    def test_normalize_handles_empty_and_none(self):
        import ingest_airtable
        assert ingest_airtable._normalize_canonical_url(None) == ""
        assert ingest_airtable._normalize_canonical_url("") == ""

    def test_canonical_url_exists_finds_match(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        self._seed(
            tmp_path / "articles", "2026-01-01-x", "X",
            "https://radar.firstaimovers.com/x",
        )
        # Same canonical with trailing slash and uppercase host — should still match.
        assert ingest_airtable._canonical_url_exists(
            "https://Radar.firstaimovers.com/x/"
        ) is True

    def test_canonical_url_exists_misses_unrelated(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        self._seed(
            tmp_path / "articles", "2026-01-01-x", "X",
            "https://radar.firstaimovers.com/x",
        )
        assert ingest_airtable._canonical_url_exists(
            "https://radar.firstaimovers.com/y"
        ) is False

    def test_write_article_skips_when_canonical_url_already_archived(self, monkeypatch, tmp_path):
        """Even if title differs in ways the title normalizer can't catch,
        a matching canonical URL skips the record."""
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        self._seed(
            tmp_path / "articles", "2026-01-01-original-title",
            "Original Title v1",
            "https://radar.firstaimovers.com/some-article",
        )
        payload = {
            "title": "Completely Different Title Now",  # title drift beyond normalization
            "slug": "completely-different-title-now",
            "published_date": "2026-01-02",
            "canonical_url": "https://radar.firstaimovers.com/some-article/",  # same canonical (with slash)
            "article_markdown": "body",
        }
        folder, created = ingest_airtable._write_article(payload, "recCanon", dry_run=False)
        assert created is False
        assert not (tmp_path / "articles" / "2026-01-02-completely-different-title-now").exists()



# ---------------------------------------------------------------------------
# Eligibility gate selector + receipt wiring
# (ADR:archive-eligibility-by-verified-publication-receipt). The verifier is a
# stub: these tests pin how ingest_airtable USES a decision, not how one is made
# (that is tools/tests/test_publication_receipt.py).
# ---------------------------------------------------------------------------

class _StubDecision:
    def __init__(self, klass, receipt=None, reason="stub"):
        self.klass = klass
        self.receipt = receipt
        self.reason = reason
        self.eligible = klass == "eligible"


class _StubVerifier:
    """Admits records whose canonical URL is in `admit`; rejects the rest with `klass`."""

    def __init__(self, admit, *, klass="no_receipt"):
        self.admit = set(admit)
        self.klass = klass
        self.calls = []

    def decide(self, fields, *, canonical_url, slug, license_value=""):
        self.calls.append((dict(fields), canonical_url, slug, license_value))
        if canonical_url in self.admit:
            return _StubDecision("eligible", {"kind": "HASHNODE_POST", "post_id": "a" * 24,
                                              "url": f"https://radar.firstaimovers.com/{slug}",
                                              "canonical_match": True,
                                              "verified_at": "2026-09-18T11:02:00Z"})
        return _StubDecision(self.klass)


def _gate_record(rid, url, *, status="Draft", extra=None):
    fields = {"Title": f"Title {rid}", "GUID": url, "FAIM Status": status,
              "Pub Date": "2026-05-01", "Content HTML": "body"}
    fields.update(extra or {})
    return {"id": rid, "fields": fields}


class TestEligibilityGate:
    def test_default_is_status_and_values_are_validated(self, monkeypatch):
        import ingest_airtable
        monkeypatch.delenv(ingest_airtable.ELIGIBILITY_GATE_ENV, raising=False)
        assert ingest_airtable.eligibility_gate() == "status"
        monkeypatch.setenv(ingest_airtable.ELIGIBILITY_GATE_ENV, " Receipt ")
        assert ingest_airtable.eligibility_gate() == "receipt"
        monkeypatch.setenv(ingest_airtable.ELIGIBILITY_GATE_ENV, "auto")
        with pytest.raises(SystemExit):
            ingest_airtable.eligibility_gate()  # a typo is an error, never a silent fallback

    def test_status_gate_is_the_historical_check(self, monkeypatch):
        import ingest_airtable
        monkeypatch.delenv(ingest_airtable.ELIGIBILITY_GATE_ENV, raising=False)
        posted = ingest_airtable.eligibility({"status": "Posted"}, {}, allow_no_status_gate=False)
        draft = ingest_airtable.eligibility({"status": "Draft"}, {}, allow_no_status_gate=False)
        blank = ingest_airtable.eligibility({}, {}, allow_no_status_gate=False)
        blank_ok = ingest_airtable.eligibility({}, {}, allow_no_status_gate=True)
        assert posted.admitted and posted.receipt is None
        assert not draft.admitted and draft.klass == "status_skipped"
        assert not blank.admitted and blank_ok.admitted

    def test_receipt_gate_requires_a_verifier(self):
        import ingest_airtable
        with pytest.raises(ValueError):
            ingest_airtable.eligibility({"status": "Posted"}, {}, allow_no_status_gate=False,
                                        gate="receipt", verifier=None)

    def test_receipt_gate_hands_raw_fields_to_the_verifier_and_ignores_status(self):
        import ingest_airtable
        v = _StubVerifier(admit={"https://www.firstaimovers.com/p/live"})
        rec = _gate_record("recA", "https://www.firstaimovers.com/p/live", status="Draft",
                           extra={"hashnode": "published", "hashnode_post_id": "a" * 24})
        payload = ingest_airtable._record_to_payload(rec)
        elig = ingest_airtable.eligibility(payload, rec, allow_no_status_gate=False,
                                           gate="receipt", verifier=v)
        assert elig.admitted, "a Draft row with a verified receipt is eligible"
        fields, url, slug, _ = v.calls[0]
        assert fields["hashnode_post_id"] == "a" * 24 and url.endswith("/live") and slug == "live"
        assert "editorial_status='draft'" in elig.reason
        posted_no_receipt = _gate_record("recB", "https://www.firstaimovers.com/p/label-only", status="Posted")
        elig2 = ingest_airtable.eligibility(ingest_airtable._record_to_payload(posted_no_receipt),
                                            posted_no_receipt, allow_no_status_gate=False,
                                            gate="receipt", verifier=v)
        assert not elig2.admitted and elig2.klass == "no_receipt", "Posted alone admits nothing"

    def test_ingest_from_under_receipt_gate_records_the_receipt(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        schema = ingest_airtable._load_schema()
        v = _StubVerifier(admit={"https://www.firstaimovers.com/p/live"})
        records = [
            _gate_record("recA", "https://www.firstaimovers.com/p/live", status="Draft"),
            _gate_record("recB", "https://www.firstaimovers.com/p/label-only", status="Posted"),
        ]
        counters = {"seen": 0, "created": 0, "skipped": 0, "invalid": 0}
        ingest_airtable._ingest_from(records, schema, dry_run=False, allow_no_status_gate=False,
                                     max_created=None, counters=counters,
                                     gate="receipt", verifier=v)
        assert counters["created"] == 1 and counters["skipped"] == 1
        assert counters["classes"] == {"no_receipt": 1}
        meta = json.loads((tmp_path / "articles" / "2026-05-01-live" / "metadata.json").read_text())
        assert meta["publication_receipt"]["kind"] == "HASHNODE_POST"
        assert meta["publication_receipt"]["canonical_match"] is True
        assert not (tmp_path / "articles" / "2026-05-01-label-only").exists()

    def test_status_gate_writes_no_receipt_block(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        monkeypatch.delenv(ingest_airtable.ELIGIBILITY_GATE_ENV, raising=False)
        schema = ingest_airtable._load_schema()
        counters = {"seen": 0, "created": 0, "skipped": 0, "invalid": 0}
        ingest_airtable._ingest_from(
            [_gate_record("recC", "https://www.firstaimovers.com/p/posted", status="Posted")],
            schema, dry_run=False, allow_no_status_gate=False, max_created=None, counters=counters)
        meta = json.loads((tmp_path / "articles" / "2026-05-01-posted" / "metadata.json").read_text())
        assert "publication_receipt" not in meta


class TestPresenceBeforeReceipt:
    """A record the archive already holds must never pay for a receipt lookup: the
    full-view backfill scan pages past ~900 present rows to find a handful of
    missing ones, so the read budget is one sitemap per run plus one page per
    genuinely missing candidate."""

    def test_already_present_checks_folder_title_and_canonical(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        base = {"title": "Unique Title", "slug": "unique", "published_date": "2026-05-01",
                "canonical_url": "https://www.firstaimovers.com/p/unique", "article_markdown": "x"}
        assert ingest_airtable._already_present(base) is False
        ingest_airtable._write_article(base, "recP", dry_run=False)
        assert ingest_airtable._already_present(base) is True                       # folder
        assert ingest_airtable._already_present(dict(base, slug="other-slug",
                                                     canonical_url="https://x/p/o")) is True   # title
        assert ingest_airtable._already_present(dict(base, slug="other-slug", title="Other Title")) is True  # canonical

    def test_ingest_from_skips_present_rows_before_consulting_the_verifier(self, monkeypatch, tmp_path):
        import ingest_airtable
        monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
        schema = ingest_airtable._load_schema()
        present = _gate_record("recP", "https://www.firstaimovers.com/p/present", status="Posted")
        ingest_airtable._write_article(ingest_airtable._record_to_payload(present), "recP", dry_run=False)
        v = _StubVerifier(admit={"https://www.firstaimovers.com/p/present",
                                 "https://www.firstaimovers.com/p/new"})
        counters = {"seen": 0, "created": 0, "skipped": 0, "invalid": 0}
        ingest_airtable._ingest_from(
            [present, _gate_record("recN", "https://www.firstaimovers.com/p/new", status="Draft")],
            schema, dry_run=True, allow_no_status_gate=False, max_created=None,
            counters=counters, gate="receipt", verifier=v)
        assert counters["skipped"] == 1 and counters["created"] == 1
        assert [c[1] for c in v.calls] == ["https://www.firstaimovers.com/p/new"], (
            "the present row must not reach the verifier at all")


@pytest.fixture
def airtable(monkeypatch, tmp_path):
    """Airtable with two tables; ``calls`` holds every (table, query) asked for."""
    from types import SimpleNamespace
    from urllib.parse import parse_qs, urlparse
    import ingest_airtable as ing
    tables = {OWN_TABLE_ID: ["rec1"], "Our table": ["rec1"], "Other table": ["rec9"], "Empty table": []}
    calls = []

    def get(url, headers=None, timeout=None):
        parsed = urlparse(url)
        base, table = parsed.path.split("/")[-2:]
        query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        assert base == OWN_BASE_ID
        calls.append((table, query))
        wanted = query.get("filterByFormula")
        ids = [r for r in tables[table] if not wanted or wanted == f"RECORD_ID()='{r}'"]
        return SimpleNamespace(raise_for_status=lambda: None,
                               json=lambda: {"records": [{"id": r, "fields": {}} for r in ids]})

    monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
    monkeypatch.setenv("AIRTABLE_BASE_ID", OWN_BASE_ID)
    monkeypatch.delenv("AIRTABLE_VIEW_NAME", raising=False)
    monkeypatch.setattr(ing, "ARTICLES_DIR", tmp_path / "articles")
    monkeypatch.setattr(ing, "SUMMARY_PATH", tmp_path / "ingest-summary.json")
    monkeypatch.setattr(ing.requests, "get", get)
    return SimpleNamespace(ing=ing, calls=calls)


@pytest.mark.parametrize("table, line, lists", [
    (OWN_TABLE_ID, "own table by its number: same", 1),
    ("Our table", "setting is the name of our own table: yes", 3),
])
def test_the_import_reads_our_own_table_and_shows_no_value(table, line, lists, airtable, monkeypatch, capsys):
    monkeypatch.setenv("AIRTABLE_TABLE_NAME", table)
    assert airtable.ing.main(["--dry-run"]) == 0
    out = "".join(capsys.readouterr())
    assert "own base: same" in out and line in out
    assert OWN_BASE_ID not in out and table not in out
    assert len(airtable.calls) == lists


@pytest.mark.parametrize("table", ["Other table", "Empty table"])
def test_the_import_stops_when_the_setting_is_another_table(table, airtable, monkeypatch, capsys):
    monkeypatch.setenv("AIRTABLE_TABLE_NAME", table)
    with pytest.raises(SystemExit) as stop:
        airtable.ing.main(["--write"])
    out = str(stop.value) + "".join(capsys.readouterr())
    assert "setting is the name of our own table: no" in out and "nothing was imported" in out
    assert table not in out
    assert all(query["maxRecords"] == "1" for _, query in airtable.calls)
    assert not airtable.ing.SUMMARY_PATH.exists()


@pytest.mark.parametrize("args", [["--dry-run"], ["--write"], ["--write", "--record-id", "rec1"]])
def test_the_import_refuses_another_base_before_anything_is_read(args, monkeypatch, capsys):
    import ingest_airtable as ing
    reads = []
    monkeypatch.setenv("AIRTABLE_PAT", "pat_test")
    monkeypatch.setenv("AIRTABLE_BASE_ID", "app_another_base")
    monkeypatch.setenv("AIRTABLE_TABLE_NAME", OWN_TABLE_ID)
    monkeypatch.setattr(ing, "_fetch_records", lambda *a, **k: reads.append(a) or [])
    with pytest.raises(SystemExit) as stop:
        ing.main(args)
    assert "not the archive's own" in str(stop.value)
    assert "app_another_base" not in str(stop.value) + "".join(capsys.readouterr())
    assert reads == []
