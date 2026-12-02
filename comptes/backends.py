"""Backend d'authentification : connexion par courriel ou par telephone.

L'identifiant saisi est d'abord cherche comme courriel (insensible a
la casse), puis comme numero de telephone. Le mot de passe est verifie
avec le hachage Django, jamais en clair.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailOrPhoneBackend(ModelBackend):
    """Authentifie un utilisateur par son courriel ou son telephone."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        if username is None:
            username = kwargs.get(UserModel.USERNAME_FIELD)
        if username is None or password is None:
            return None
        identifiant = username.strip()
        utilisateur = None
        try:
            utilisateur = UserModel.objects.get(email__iexact=identifiant)
        except UserModel.DoesNotExist:
            try:
                utilisateur = UserModel.objects.get(telephone=identifiant)
            except UserModel.DoesNotExist:
                return None
        if utilisateur.check_password(password) and self.user_can_authenticate(
            utilisateur
        ):
            return utilisateur
        return None
