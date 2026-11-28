"""Keep time: 30 or 90 days, or until deleted; anything else is refused."""
import pytest
from pydantic import ValidationError

from app.schemas.user import UserSettings


@pytest.mark.parametrize("days", [30, 90, None])
def test_allowed_keep_times(days):
    assert UserSettings(retention_days=days).retention_days == days


@pytest.mark.parametrize("days", [0, 7, 60, 365, -1])
def test_other_keep_times_are_refused(days):
    with pytest.raises(ValidationError):
        UserSettings(retention_days=days)
