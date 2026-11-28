"""Invitation email content: link to the welcome page, steps, and never a password."""
from app.services.invitations import _content, welcome_link


def test_link_points_to_welcome_page_with_email():
    link = welcome_link("anna+test@example.com")
    assert link.endswith("/welcome?email=anna%2Btest%40example.com")


def test_email_has_steps_and_no_password():
    c = _content("Anna <b>", "https://app/welcome?email=a%40x.com", "Ben")
    assert "Forgot password?" in c["plainText"] and "Ben has invited you" in c["plainText"]
    assert "password:" not in c["plainText"].lower().replace("set your password:", "")
    assert "Anna &lt;b&gt;" in c["html"]  # names are escaped in HTML
    assert "—" not in c["plainText"] + c["html"]  # no em dashes in copy
