from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
<<<<<<< HEAD
from sqlalchemy import create_engine, inspect
=======
from sqlalchemy import create_engine, inspect, text
>>>>>>> loop/work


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
<<<<<<< HEAD
    assert script.get_heads() == ["20261024_17"]
=======
    assert script.get_heads() == ["20261216_36"]
>>>>>>> loop/work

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
<<<<<<< HEAD
=======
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
            user_indexes = {
                index["name"] for index in inspect(connection).get_indexes("users")
            }
            referral_columns = {
                column["name"]
                for column in inspect(connection).get_columns("referrals")
            }
            referral_indexes = {
                index["name"] for index in inspect(connection).get_indexes("referrals")
            }
            referral_reward_columns = {
                column["name"]
                for column in inspect(connection).get_columns("referral_rewards")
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
            business_columns = {
                column["name"] for column in inspect(connection).get_columns("businesses")
            }
            chat_columns = {
                column["name"]
                for column in inspect(connection).get_columns("chat_conversations")
            }
            ledger_columns = {
                column["name"] for column in inspect(connection).get_columns("ledger_entries")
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
>>>>>>> loop/work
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
<<<<<<< HEAD
=======
            assert {"event", "visitor_id", "user_id", "consented", "created_at"} <= funnel_columns
            assert "ix_funnel_events_event_created" in funnel_indexes
            assert {"id", "visitor_id", "consented", "created_at"} <= consent_columns
            assert {
                "ix_analytics_consents_visitor_id",
                "ix_analytics_consents_visitor_created",
            } <= consent_indexes
            assert "is_demo" in user_columns
            assert {
                "weekly_digest_opt_in",
                "weekly_digest_last_sent_at",
                "telegram_chat_id",
                "telegram_link_token_hash",
                "telegram_link_expires_at",
                "referral_code",
            } <= user_columns
            assert "uq_users_telegram_chat_id" in user_indexes
            assert "uq_users_referral_code" in user_indexes
            assert {
                "referrer_user_id",
                "referred_user_id",
                "referral_code",
                "first_paid_invoice_id",
            } <= referral_columns
            assert "ix_referrals_referrer_created" in referral_indexes
            assert {
                "referral_id",
                "beneficiary_user_id",
                "days",
                "status",
                "applied_subscription_id",
            } <= referral_reward_columns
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
                "business_id",
            } <= accounting_columns
            assert {
                "id",
                "owner_id",
                "name",
                "sector_id",
                "stage",
                "short_description",
                "location",
                "currency",
                "archived_at",
            } <= business_columns
            assert "business_id" in plan_columns
            assert "business_id" in chat_columns
            assert "business_id" in ledger_columns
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


def test_referral_migration_backfills_existing_users(
    monkeypatch, tmp_path
) -> None:
    api_root = Path(__file__).resolve().parents[1]
    config = Config(str(api_root / "alembic.ini"))
    config.set_main_option("script_location", str(api_root / "migrations"))
    database_path = tmp_path / "existing-user.sqlite"
    database_url = f"sqlite:///{database_path.as_posix()}"
    config.set_main_option("sqlalchemy.url", database_url)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    command.upgrade(config, "20261214_34")
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users "
                    "(id, email, name, role, auth_provider, email_verified) "
                    "VALUES ('legacy-user', 'legacy@example.com', 'Legacy User', "
                    "'tadbirkor', 'credentials', 0)"
                )
            )
        command.upgrade(config, "head")

        with engine.connect() as connection:
            referral_code = connection.scalar(
                text("SELECT referral_code FROM users WHERE id = 'legacy-user'")
            )
        assert isinstance(referral_code, str)
        assert len(referral_code) == 12
    finally:
        engine.dispose()


def test_business_migration_backfills_existing_resources(
    monkeypatch, tmp_path
) -> None:
    api_root = Path(__file__).resolve().parents[1]
    config = Config(str(api_root / "alembic.ini"))
    config.set_main_option("script_location", str(api_root / "migrations"))
    database_path = tmp_path / "existing-business-data.sqlite"
    database_url = f"sqlite:///{database_path.as_posix()}"
    config.set_main_option("sqlalchemy.url", database_url)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    command.upgrade(config, "20261215_35")
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users "
                    "(id, email, name, role, auth_provider, email_verified, referral_code) "
                    "VALUES ('legacy-business-owner', 'legacy-business@example.com', "
                    "'Legacy Business Owner', 'tadbirkor', 'credentials', 0, 'LEGACYBIZ01')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO saved_business_plans "
                    "(id, owner_id, business_name, location, sector_id, inputs, "
                    "request_payload, generated_plan) "
                    "VALUES ('legacy-business-plan', 'legacy-business-owner', "
                    "'Legacy Bakery', 'Tashkent', 'retail_shop', '{}', '{}', '{}')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO chat_conversations "
                    "(id, owner_id, title) "
                    "VALUES ('legacy-business-chat', 'legacy-business-owner', 'Legacy chat')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO ledger_entries "
                    "(id, owner_id, entry_date, category, amount, currency) "
                    "VALUES ('legacy-business-ledger', 'legacy-business-owner', "
                    "'2026-01-01', 'sales', 100, 'UZS')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO accounting_records "
                    "(id, owner_id, resource, client_id, data) "
                    "VALUES ('legacy-business-record', 'legacy-business-owner', "
                    "'sales', 'legacy-client', '{}')"
                )
            )
        command.upgrade(config, "head")

        with engine.connect() as connection:
            business = connection.execute(
                text(
                    "SELECT id, name, sector_id, stage, location, currency "
                    "FROM businesses WHERE owner_id = 'legacy-business-owner'"
                )
            ).one()
            linked_business_ids = [
                connection.scalar(
                    text(f"SELECT business_id FROM {table} WHERE id = :id"),
                    {"id": row_id},
                )
                for table, row_id in (
                    ("saved_business_plans", "legacy-business-plan"),
                    ("chat_conversations", "legacy-business-chat"),
                    ("ledger_entries", "legacy-business-ledger"),
                    ("accounting_records", "legacy-business-record"),
                )
            ]
        assert business.name == "Legacy Bakery"
        assert business.sector_id == "retail_shop"
        assert business.stage == "idea"
        assert business.location == "Tashkent"
        assert business.currency == "UZS"
        assert linked_business_ids == [business.id] * 4
>>>>>>> loop/work
    finally:
        engine.dispose()
