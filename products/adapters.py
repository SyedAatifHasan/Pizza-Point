from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.account.adapter import DefaultAccountAdapter
from products.models import Profile


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)

        # Extract email from social account data
        email = ''
        if sociallogin.account.extra_data:
            email = (
                sociallogin.account.extra_data.get('email') or
                sociallogin.account.extra_data.get('email_address') or
                ''
            )

        # Sync email to User model
        if email and not user.email:
            user.email = email
            user.save()

        # Create or update Profile
        Profile.objects.update_or_create(
            user=user,
            defaults={
                'email': email or user.email,
                'phone': '',
                'address': '',
            }
        )
        return user

    def populate_user(self, request, sociallogin, data):
        user = super().populate_user(request, sociallogin, data)
        # Make sure email is set on the user object
        if not user.email:
            user.email = data.get('email', '')
        return user