import pytest

from finadvisor_api.config import load_settings


def test_development_settings_have_local_defaults() -> None:
    settings = load_settings({})

    assert settings.environment == "development"
    assert settings.database_url == "sqlite:///./finadvisor.db"
    assert settings.redis_url == "redis://localhost:6379/0"
    assert settings.email_provider == "disabled"
<<<<<<< HEAD
=======
    assert settings.notifier_provider == "email"
>>>>>>> loop/work
    assert settings.payment_provider == "disabled"
    assert settings.email_port == 587
    assert settings.gemini_model == "gemini-3.5-flash-lite"
    assert settings.gemini_timeout_seconds == 30
    assert settings.tavily_api_key is None
    assert settings.openai_timeout_seconds == 30
    assert settings.cors_allowed_origins == (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    )


def test_cors_origins_are_configurable_and_must_be_origins() -> None:
    settings = load_settings({"CORS_ALLOWED_ORIGINS": "https://app.example, https://admin.example/"})

    assert settings.cors_allowed_origins == ("https://app.example", "https://admin.example")

    with pytest.raises(ValueError, match="only an origin"):
        load_settings({"CORS_ALLOWED_ORIGINS": "https://app.example/path"})


def test_settings_load_optional_integrations_and_api_urls() -> None:
    settings = load_settings(
        {
            "GOOGLE_CLIENT_ID": "google-client-id-placeholder",
            "GOOGLE_CLIENT_SECRET": "google-client-secret-placeholder",
            "FACEBOOK_CLIENT_ID": "facebook-client-id-placeholder",
            "FACEBOOK_CLIENT_SECRET": "facebook-client-secret-placeholder",
            "INTERNAL_API_KEY": "internal-key-placeholder",
            "EMAIL_PROVIDER": "smtp",
            "EMAIL_HOST": "mail.example",
            "EMAIL_USERNAME": "mailer",
            "EMAIL_PASSWORD": "email-password-placeholder",
            "EMAIL_FROM": "team@example.test",
<<<<<<< HEAD
=======
            "NOTIFIER_PROVIDER": "telegram",
            "TELEGRAM_BOT_TOKEN": "bot-token-placeholder",
            "TELEGRAM_BOT_USERNAME": "finadvisor_test_bot",
            "TELEGRAM_WEBHOOK_SECRET": "webhook-secret-placeholder",
>>>>>>> loop/work
            "RESEND_API_KEY": "resend-key-placeholder",
            "PAYMENT_PROVIDER": "test-provider",
            "PAYMENT_PUBLIC_KEY": "payment-public-placeholder",
            "PAYMENT_SECRET_KEY": "payment-secret-placeholder",
            "PAYMENT_WEBHOOK_SECRET": "webhook-secret-placeholder",
            "SENTRY_DSN": "https://public@example.test/1",
            "GEMINI_API_KEY": "gemini-key-placeholder",
            "GEMINI_MODEL": "gemini-test-model",
            "TAVILY_API_KEY": "tavily-key-placeholder",
        }
    )

    assert settings.google_client_id == "google-client-id-placeholder"
    assert settings.google_client_secret == "google-client-secret-placeholder"
    assert settings.facebook_client_id == "facebook-client-id-placeholder"
    assert settings.facebook_client_secret == "facebook-client-secret-placeholder"
    assert settings.internal_api_key == "internal-key-placeholder"
    assert settings.email_provider == "smtp"
    assert settings.email_host == "mail.example"
    assert settings.email_username == "mailer"
    assert settings.email_from == "team@example.test"
<<<<<<< HEAD
=======
    assert settings.notifier_provider == "telegram"
    assert settings.telegram_bot_token == "bot-token-placeholder"
    assert settings.telegram_bot_username == "finadvisor_test_bot"
    assert settings.telegram_webhook_secret == "webhook-secret-placeholder"
>>>>>>> loop/work
    assert settings.resend_api_key == "resend-key-placeholder"
    assert settings.payment_provider == "test-provider"
    assert settings.payment_public_key == "payment-public-placeholder"
    assert settings.payment_secret_key == "payment-secret-placeholder"
    assert settings.payment_webhook_secret == "webhook-secret-placeholder"
    assert settings.sentry_dsn == "https://public@example.test/1"
    assert settings.gemini_api_key == "gemini-key-placeholder"
    assert settings.gemini_model == "gemini-test-model"
    assert settings.tavily_api_key == "tavily-key-placeholder"
    assert settings.finadvisor_api_url == "http://127.0.0.1:8000"
    assert settings.next_public_api_url == "http://127.0.0.1:8000"


def test_production_requires_database_and_jwt_configuration() -> None:
    with pytest.raises(
        RuntimeError,
        match="DATABASE_URL, JWT_SECRET",
    ):
        load_settings({"APP_ENV": "production"})


def test_production_loads_configured_settings() -> None:
    settings = load_settings(
        {
            "APP_ENV": "production",
            "DATABASE_URL": "postgresql+psycopg://db.example/finadvisor",
            "JWT_SECRET": "test-placeholder-jwt-secret-not-real",
            "NEXTAUTH_URL": "https://app.example",
            "EMAIL_PORT": "2525",
            "FINADVISOR_API_URL": "https://api.example",
            "NEXT_PUBLIC_API_URL": "https://api.example",
            "OPENAI_TIMEOUT_SECONDS": "12.5",
            "GEMINI_TIMEOUT_SECONDS": "8.5",
        }
    )

    assert settings.database_url == "postgresql+psycopg://db.example/finadvisor"
    assert settings.jwt_secret == "test-placeholder-jwt-secret-not-real"
    assert settings.nextauth_url == "https://app.example"
    assert settings.email_port == 2525
    assert settings.finadvisor_api_url == "https://api.example"
    assert settings.next_public_api_url == "https://api.example"
    assert settings.gemini_timeout_seconds == 8.5
    assert settings.openai_timeout_seconds == 12.5


@pytest.mark.parametrize(
    ("variable", "value", "message"),
    [
        ("NEXTAUTH_URL", "app.example", "NEXTAUTH_URL"),
        ("REDIS_URL", "https://redis.example", "REDIS_URL"),
        ("DATABASE_URL", "database-without-scheme", "DATABASE_URL"),
        ("EMAIL_PORT", "not-a-port", "EMAIL_PORT must be an integer"),
        ("EMAIL_PORT", "70000", "EMAIL_PORT must be between"),
        ("OPENAI_TIMEOUT_SECONDS", "0", "OPENAI_TIMEOUT_SECONDS"),
        ("GEMINI_TIMEOUT_SECONDS", "0", "GEMINI_TIMEOUT_SECONDS"),
        ("NOTIFIER_PROVIDER", "sms", "NOTIFIER_PROVIDER"),
    ],
)
def test_settings_reject_invalid_values(
    variable: str,
    value: str,
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        load_settings({variable: value})
