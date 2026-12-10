from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect


def test_migrations_form_one_chain_and_upgrade_fresh_sqlite(
    monkeypatch, tmp_path
) -> None:
    api_root = Path(__file__).resolve().parents[1]
    config = Config(str(api_root / "alembic.ini"))
    config.set_main_option("script_location", str(api_root / "migrations"))
    database_path = tmp_path / "fresh.sqlite"
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path.as_posix()}")
    monkeypatch.delenv("DATABASE_URL", raising=False)

    script = ScriptDirectory.from_config(config)
    revisions = list(script.walk_revisions())

    assert sum(revision.down_revision is None for revision in revisions) == 1
    assert all(not isinstance(revision.down_revision, tuple) for revision in revisions)
    assert script.get_heads() == ["20261210_31"]

    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        command.upgrade(config, "head")
        with engine.connect() as connection:
            invoice_columns = {
                column["name"] for column in inspect(connection).get_columns("invoices")
            }
            invoice_constraints = {
                constraint["name"]
                for constraint in inspect(connection).get_unique_constraints("invoices")
            }
            subscription_columns = {
                column["name"]
                for column in inspect(connection).get_columns("subscriptions")
            }
            subscription_checks = {
                constraint["name"]
                for constraint in inspect(connection).get_check_constraints(
                    "subscriptions"
                )
            }
            payment_columns = {
                column["name"] for column in inspect(connection).get_columns("payments")
            }
            payment_constraints = {
                constraint["name"]
                for constraint in inspect(connection).get_unique_constraints("payments")
            }
            refund_indexes = {
                index["name"] for index in inspect(connection).get_indexes("refunds")
            }
            commission_columns = {
                column["name"]
                for column in inspect(connection).get_columns("commission_ledger")
            }
            commission_indexes = {
                index["name"]
                for index in inspect(connection).get_indexes("commission_ledger")
            }
            statement_constraints = {
                constraint["name"]
                for constraint in inspect(connection).get_unique_constraints(
                    "commission_statements"
                )
            }
            funnel_columns = {
                column["name"] for column in inspect(connection).get_columns("funnel_events")
            }
            funnel_indexes = {
                index["name"] for index in inspect(connection).get_indexes("funnel_events")
            }
            consent_columns = {
                column["name"]
                for column in inspect(connection).get_columns("analytics_consents")
            }
            consent_indexes = {
                index["name"]
                for index in inspect(connection).get_indexes("analytics_consents")
            }
            user_columns = {
                column["name"] for column in inspect(connection).get_columns("users")
            }
            lead_columns = {
                column["name"]
                for column in inspect(connection).get_columns("sample_plan_leads")
            }
            lead_indexes = {
                index["name"]
                for index in inspect(connection).get_indexes("sample_plan_leads")
            }
            investor_lead_columns = {
                column["name"]
                for column in inspect(connection).get_columns("investor_brief_leads")
            }
            plan_columns = {
                column["name"]
                for column in inspect(connection).get_columns("saved_business_plans")
            }
            accounting_columns = {
                column["name"]
                for column in inspect(connection).get_columns("accounting_records")
            }
            accounting_preferences = {
                column["name"]
                for column in inspect(connection).get_columns("accounting_preferences")
            }
            survey_columns = {
                column["name"]
                for column in inspect(connection).get_columns("customer_surveys")
            }
            survey_indexes = {
                index["name"] for index in inspect(connection).get_indexes("customer_surveys")
            }
            survey_response_columns = {
                column["name"]
                for column in inspect(connection).get_columns(
                    "customer_survey_responses"
                )
            }
            survey_response_indexes = {
                index["name"]
                for index in inspect(connection).get_indexes(
                    "customer_survey_responses"
                )
            }
            feedback_import_columns = {
                column["name"]
                for column in inspect(connection).get_columns("feedback_imports")
            }
            feedback_import_indexes = {
                index["name"]
                for index in inspect(connection).get_indexes("feedback_imports")
            }
            feedback_item_columns = {
                column["name"]
                for column in inspect(connection).get_columns("feedback_items")
            }
            feedback_item_indexes = {
                index["name"]
                for index in inspect(connection).get_indexes("feedback_items")
            }
            investor_lead_indexes = {
                index["name"]
                for index in inspect(connection).get_indexes("investor_brief_leads")
            }
            assert "provider_checkout_id" in invoice_columns
            assert "uq_invoices_provider_checkout_id" in invoice_constraints
            assert "pending_plan" in subscription_columns
            assert "pending_amount_minor" in subscription_columns
            assert "ck_subscriptions_pending_plan" in subscription_checks
            assert {"attempt_number", "failed_at", "retry_email_sent_at"} <= payment_columns
            assert "uq_payments_invoice_attempt" in payment_constraints
            assert "ix_refunds_status_created" in refund_indexes
            assert {"revenue_date", "device_id"} <= commission_columns
            assert "ix_commission_ledger_user_date" in commission_indexes
            assert "uq_commission_statement_user_period" in statement_constraints
            assert {"event", "visitor_id", "user_id", "consented", "created_at"} <= funnel_columns
            assert "ix_funnel_events_event_created" in funnel_indexes
            assert {"id", "visitor_id", "consented", "created_at"} <= consent_columns
            assert {
                "ix_analytics_consents_visitor_id",
                "ix_analytics_consents_visitor_created",
            } <= consent_indexes
            assert "is_demo" in user_columns
            assert {
                "id",
                "email",
                "consented",
                "consent_version",
                "locale",
                "created_at",
            } <= lead_columns
            assert {
                "ix_sample_plan_leads_email",
                "ix_sample_plan_leads_email_created",
            } <= lead_indexes
            assert {
                "id",
                "email",
                "consented",
                "consent_version",
                "locale",
                "created_at",
            } <= investor_lead_columns
            assert {
                "ix_investor_brief_leads_email",
                "ix_investor_brief_leads_email_created",
            } <= investor_lead_indexes
            assert {"sector_id", "inputs"} <= plan_columns
            assert {
                "item_type",
                "unit",
                "service_duration_minutes",
                "tracks_inventory",
            } <= accounting_columns
            assert {"owner_id", "business_type"} <= accounting_preferences
            assert {
                "owner_id",
                "public_id",
                "locale",
                "title",
                "questions",
            } <= survey_columns
            assert {
                "ix_customer_surveys_owner_id",
                "ix_customer_surveys_owner_created",
            } <= survey_indexes
            assert {"survey_id", "answers", "submitted_at"} <= survey_response_columns
            assert {
                "ix_customer_survey_responses_survey_id",
                "ix_customer_survey_responses_survey_submitted",
            } <= survey_response_indexes
            assert {
                "owner_id",
                "source_format",
                "original_content",
            } <= feedback_import_columns
            assert {
                "ix_feedback_imports_owner_id",
                "ix_feedback_imports_owner_created",
            } <= feedback_import_indexes
            assert {
                "import_id",
                "owner_id",
                "sanitized_text",
                "redacted_types",
            } <= feedback_item_columns
            assert {
                "ix_feedback_items_import_id",
                "ix_feedback_items_owner_id",
                "ix_feedback_items_import_created",
            } <= feedback_item_indexes
    finally:
        engine.dispose()
