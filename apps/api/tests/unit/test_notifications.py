"""
Unit tests for notification system (Phase 5).

Tests:
- Email service
- Alert manager
- Notification preferences
- Email templates
- Notification history
"""

import shutil
import tempfile
from pathlib import Path
from unittest.mock import Mock

import pytest

from data.schemas import Property, PropertyCollection, PropertyType
from notifications import (  # Email Service; Templates; History
    AlertManager,
    DigestTemplate,
    EmailConfig,
    EmailProvider,
    EmailService,
    EmailServiceFactory,
    NewPropertyTemplate,
    PriceDropTemplate,
    TestEmailTemplate,
)

# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def temp_dir():
    """Create temporary directory for test files."""
    temp = tempfile.mkdtemp()
    yield temp
    shutil.rmtree(temp)


@pytest.fixture
def email_config():
    """Create test email configuration."""
    return EmailConfig(
        provider=EmailProvider.GMAIL,
        smtp_server="smtp.gmail.com",
        smtp_port=587,
        username="test@example.com",
        password="test_password",
        from_email="test@example.com",
        from_name="Test Sender",
        use_tls=True,
    )


@pytest.fixture
def sample_properties():
    """Create sample properties for testing."""
    return PropertyCollection(
        properties=[
            Property(
                city="Krakow",
                price=850,
                rooms=2,
                bathrooms=1,
                area_sqm=50,
                property_type=PropertyType.APARTMENT,
                has_parking=True,
                has_garden=False,
                has_pool=False,
                is_furnished=True,
                has_balcony=True,
                has_elevator=False,
            ),
            Property(
                city="Warsaw",
                price=1200,
                rooms=3,
                bathrooms=2,
                area_sqm=75,
                property_type=PropertyType.APARTMENT,
                has_parking=True,
                has_garden=True,
                has_pool=False,
                is_furnished=False,
                has_balcony=True,
                has_elevator=True,
            ),
        ],
        total_count=2,
    )


@pytest.fixture
def sample_property():
    """Create a single sample property."""
    return Property(
        city="Krakow",
        price=850,
        rooms=2,
        bathrooms=1,
        area_sqm=50,
        property_type=PropertyType.APARTMENT,
        has_parking=True,
        is_furnished=True,
    )


# ============================================================================
# Email Service Tests
# ============================================================================


class TestEmailService:
    """Tests for email service."""

    def test_email_config_creation(self, email_config):
        """Test creating email configuration."""
        assert email_config.provider == EmailProvider.GMAIL
        assert email_config.smtp_server == "smtp.gmail.com"
        assert email_config.smtp_port == 587
        assert email_config.use_tls is True

    def test_email_validation_valid(self):
        """Test email validation with valid emails."""
        config = EmailConfig(
            provider=EmailProvider.GMAIL,
            smtp_server="smtp.gmail.com",
            smtp_port=587,
            username="test@example.com",
            password="password",
            from_email="test@example.com",
        )
        service = EmailService(config)

        assert service.validate_email("user@example.com") is True
        assert service.validate_email("user.name@example.co.uk") is True
        assert service.validate_email("user+tag@example.com") is True

    def test_email_validation_invalid(self):
        """Test email validation with invalid emails."""
        config = EmailConfig(
            provider=EmailProvider.GMAIL,
            smtp_server="smtp.gmail.com",
            smtp_port=587,
            username="test@example.com",
            password="password",
            from_email="test@example.com",
        )
        service = EmailService(config)

        assert service.validate_email("invalid") is False
        assert service.validate_email("invalid@") is False
        assert service.validate_email("@example.com") is False
        assert service.validate_email("user@") is False

    def test_gmail_service_factory(self):
        """Test Gmail service creation via factory."""
        service = EmailServiceFactory.create_gmail_service(
            username="test@gmail.com", password="app_password"
        )

        assert isinstance(service, EmailService)
        assert service.config.provider == EmailProvider.GMAIL
        assert service.config.smtp_server == "smtp.gmail.com"
        assert service.config.smtp_port == 587

    def test_outlook_service_factory(self):
        """Test Outlook service creation via factory."""
        service = EmailServiceFactory.create_outlook_service(
            username="test@outlook.com", password="password"
        )

        assert isinstance(service, EmailService)
        assert service.config.provider == EmailProvider.OUTLOOK
        assert service.config.smtp_server == "smtp-mail.outlook.com"

    def test_email_statistics(self, email_config):
        """Test email sending statistics."""
        service = EmailService(email_config)

        stats = service.get_statistics()
        assert stats["sent"] == 0
        assert stats["failed"] == 0
        assert stats["total"] == 0
        assert stats["success_rate"] == 0


# ============================================================================
# Alert Manager Tests
# ============================================================================


class TestAlertManager:
    """Tests for alert manager."""

    @pytest.fixture
    def mock_email_service(self):
        """Create mock email service."""
        service = Mock(spec=EmailService)
        service.send_email = Mock(return_value=True)
        return service

    @pytest.fixture
    def alert_manager(self, mock_email_service, temp_dir):
        """Create alert manager with mock email service."""
        return AlertManager(email_service=mock_email_service, storage_path=temp_dir)

    def test_alert_manager_initialization(self, alert_manager):
        """Test alert manager initialization."""
        assert alert_manager.email_service is not None
        assert alert_manager.storage_path.exists()

    def test_check_price_drops(self, alert_manager):
        """Test price drop detection."""
        current = PropertyCollection(
            properties=[
                Property(
                    city="Krakow",
                    price=800,  # Dropped from 1000
                    rooms=2,
                    bathrooms=1,
                    area_sqm=50,
                    property_type=PropertyType.APARTMENT,
                )
            ],
            total_count=1,
        )

        previous = PropertyCollection(
            properties=[
                Property(
                    city="Krakow",
                    price=1000,
                    rooms=2,
                    bathrooms=1,
                    area_sqm=50,
                    property_type=PropertyType.APARTMENT,
                )
            ],
            total_count=1,
        )

        drops = alert_manager.check_price_drops(current, previous, threshold_percent=5.0)

        assert len(drops) == 1
        assert drops[0]["old_price"] == 1000
        assert drops[0]["new_price"] == 800
        assert drops[0]["percent_drop"] == 20.0
        assert drops[0]["savings"] == 200

    def test_check_price_drops_below_threshold(self, alert_manager):
        """Test price drops below threshold are ignored."""
        current = PropertyCollection(
            properties=[
                Property(
                    city="Krakow",
                    price=980,  # Only 2% drop
                    rooms=2,
                    bathrooms=1,
                    area_sqm=50,
                    property_type=PropertyType.APARTMENT,
                )
            ],
            total_count=1,
        )

        previous = PropertyCollection(
            properties=[
                Property(
                    city="Krakow",
                    price=1000,
                    rooms=2,
                    bathrooms=1,
                    area_sqm=50,
                    property_type=PropertyType.APARTMENT,
                )
            ],
            total_count=1,
        )

        drops = alert_manager.check_price_drops(current, previous, threshold_percent=5.0)

        assert len(drops) == 0

    def test_alert_statistics(self, alert_manager):
        """Test getting alert statistics."""
        stats = alert_manager.get_alert_statistics()

        assert "total_sent" in stats
        assert "pending" in stats
        assert stats["total_sent"] >= 0


# ============================================================================
# Notification Preferences Tests
# ============================================================================


# ============================================================================
# Digest Scheduler Tests
# ============================================================================


# ============================================================================
# Email Templates Tests
# ============================================================================


class TestEmailTemplates:
    """Tests for email templates."""

    def test_price_drop_template(self, sample_property):
        """Test price drop email template rendering."""
        property_info = {
            "property": sample_property,
            "old_price": 1000,
            "new_price": 850,
            "percent_drop": 15.0,
            "savings": 150,
        }

        subject, html = PriceDropTemplate.render(property_info)

        assert "🔔" in subject or "Price Drop" in subject
        assert "Krakow" in subject
        assert "$850" in html or "850" in html
        assert "$1,000" in html or "1000" in html

    def test_new_property_template(self, sample_properties):
        """Test new property match template rendering."""
        subject, html = NewPropertyTemplate.render(
            search_name="My Search",
            properties=sample_properties.properties,
            max_display=5,
        )

        assert "My Search" in subject
        assert "2" in subject  # Number of properties
        assert "Krakow" in html
        assert "Warsaw" in html

    def test_digest_template(self):
        """Test digest email template rendering."""
        data = {
            "new_properties": 15,
            "price_drops": 5,
            "avg_price": 950,
            "total_properties": 1234,
            "average_price": 975,
        }

        subject, html = DigestTemplate.render(digest_type="daily", data=data)

        assert "Daily" in subject or "daily" in subject.lower()
        assert "15" in html  # New properties count
        assert "5" in html  # Price drops count

    def test_test_email_template(self):
        """Test email template rendering."""
        subject, html = TestEmailTemplate.render(user_name="John")

        assert "Test" in subject
        assert "John" in html or "Hi" in html
        assert "configuration" in html.lower()


# ============================================================================
# Notification History Tests
# ============================================================================


def test_i18n_contains_notification_ui_keys():
    from i18n.translations import TRANSLATIONS

    required_keys = {
        "gmail",
        "outlook",
        "custom_smtp",
        "enable_notifications",
        "instant",
        "hourly",
        "daily_digest",
        "weekly_digest",
        "alert_frequency",
        "frequency_help",
        "price_drop_threshold",
        "threshold_help",
        "max_alerts_per_day",
        "alerts_limit_help",
        "quiet_hours",
        "quiet_hours_desc",
        "quiet_hours_start",
        "quiet_hours_end",
        "digest_send_time",
        "weekly_digest_day",
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
        "sunday",
        "alert_types",
        "price_drop_alerts",
        "price_drop_help",
        "new_property_alerts",
        "new_property_help",
        "saved_search_matches",
        "saved_search_help",
        "market_updates",
        "market_updates_help",
        "save_preferences",
        "preferences_saved",
        "preferences_error",
        "notification_history",
        "recent_notifications",
        "last_20",
        "notification_type",
        "status",
        "sent",
        "delivered",
        "error",
        "notification_stats",
        "total_sent",
        "delivery_rate",
        "failed",
    }

    for lang, strings in TRANSLATIONS.items():
        missing = sorted(k for k in required_keys if k not in strings)
        assert missing == [], f"Missing i18n keys for {lang}: {missing}"


def test_i18n_all_languages_cover_english_keys():
    from i18n.translations import TRANSLATIONS

    english_keys = set(TRANSLATIONS["en"].keys())
    assert english_keys, "English translation keys should not be empty"

    for lang, strings in TRANSLATIONS.items():
        missing = sorted(k for k in english_keys if k not in strings)
        assert missing == [], f"Missing i18n keys for {lang}: {missing}"

        non_string = sorted(k for k in english_keys if not isinstance(strings.get(k), str))
        assert non_string == [], f"Non-string i18n values for {lang}: {non_string}"


def test_get_text_literal_keys_exist_in_translations():
    import ast

    from i18n.translations import TRANSLATIONS

    repo_root = Path(__file__).resolve().parents[2]
    scan_roots = [
        "agents",
        "ai",
        "analytics",
        "api",
        "config",
        "data",
        "models",
        "notifications",
        "rules",
        "scripts",
        "tools",
        "utils",
        "vector_store",
        "workflows",
    ]

    keys: set[str] = set()
    for rel_root in scan_roots:
        root = repo_root / rel_root
        if not root.exists():
            continue

        for path in root.rglob("*.py"):
            if path.name == "translations.py" and path.parent.name == "i18n":
                continue

            content = path.read_text(encoding="utf-8")
            tree = ast.parse(content, filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                if not isinstance(node.func, ast.Name) or node.func.id != "get_text":
                    continue
                if not node.args:
                    continue
                first_arg = node.args[0]
                if isinstance(first_arg, ast.Constant) and isinstance(first_arg.value, str):
                    keys.add(first_arg.value)

    missing = sorted(k for k in keys if k not in TRANSLATIONS["en"])
    assert missing == [], f"get_text() uses unknown i18n keys: {missing}"


def test_i18n_get_text_fallbacks_and_helpers():
    from i18n.translations import get_available_languages, get_language_name, get_text

    assert get_text("app_title", "en") != "app_title"
    assert get_text("does_not_exist", "en") == "does_not_exist"
    assert get_text("app_title", "xx") == get_text("app_title", "en")
    assert get_language_name("en")
    assert get_language_name("xx") == "xx"
    langs = get_available_languages()
    assert "en" in langs


def test_i18n_normalize_translations_repairs_non_string_values():
    from i18n.translations import TRANSLATIONS, _normalize_translations

    original = TRANSLATIONS["pl"]["app_title"]
    try:
        TRANSLATIONS["pl"]["app_title"] = 123
        _normalize_translations(TRANSLATIONS, base_lang="en")
        assert TRANSLATIONS["pl"]["app_title"] == TRANSLATIONS["en"]["app_title"]
    finally:
        TRANSLATIONS["pl"]["app_title"] = original
