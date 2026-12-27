from django.contrib.auth.tokens import PasswordResetTokenGenerator


class EmailChangeTokenGenerator(PasswordResetTokenGenerator):
    def _make_hash_value(self, user, timestamp):
        # Bind the token to PK, password hash, current email, and requested new email.
        # Changing password, current email (e.g. once confirmed), or target email invalidates it.
        pending_new_email = getattr(user, "_pending_new_email", "")
        return (
            f"{user.pk}{timestamp}{user.password}{user.email}{pending_new_email}"
        )

    def make_token_for_email(self, user, new_email):
        user._pending_new_email = (new_email or "").strip().lower()
        try:
            return self.make_token(user)
        finally:
            delattr(user, "_pending_new_email")

    def check_token_for_email(self, user, token, new_email):
        user._pending_new_email = (new_email or "").strip().lower()
        try:
            return self.check_token(user, token)
        finally:
            delattr(user, "_pending_new_email")


email_change_token_generator = EmailChangeTokenGenerator()