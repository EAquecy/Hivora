import time
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponseRedirect
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api import Conflict
from core.models import Notification
from core.services import notify

from . import google, services
from .models import RESERVED_HANDLES, Block, Follow, User, handle_validator


def person(user):
    if user.deleted_at:
        return {"handle": None, "name": "Deleted creator"}
    return {"handle": user.handle, "name": user.display_name}


def me(user):
    return {
        **person(user),
        "email": user.email,
        "bio": user.bio,
        "email_verified": bool(user.email_verified_at),
        "is_reviewer": user.is_reviewer,
        "has_password": user.has_usable_password(),
        "unread": user.notifications.filter(read_at=None).count(),
    }


def get_person(handle, viewer):
    user = User.objects.filter(handle=handle, deleted_at=None).first()
    if not user or (viewer.is_authenticated and Block.objects.filter(blocker=user, blocked=viewer).exists()):
        raise Http404
    return user


@method_decorator(csrf_protect, name="dispatch")
class PublicForm(APIView):
    """Forms used while signed out. DRF skips CSRF for those, so it is added back."""

    permission_classes = [AllowAny]
    throttle_scope = "auth"


class JoinInput(serializers.Serializer):
    """What everyone gives to join, however they sign in."""

    display_name = serializers.CharField(max_length=60)
    handle = serializers.CharField(max_length=30)
    date_of_birth = serializers.DateField()
    accept_terms = serializers.BooleanField()

    def validate_handle(self, value):
        value = value.lower().lstrip("@")
        handle_validator(value)
        if value in RESERVED_HANDLES or value.startswith("deleted_") or value == settings.BRAND_NAME.lower():
            raise serializers.ValidationError("That username is reserved.")
        if User.objects.filter(handle=value).exists():
            raise serializers.ValidationError("That username is taken.")
        return value

    def validate_date_of_birth(self, value):
        if not services.old_enough(value):
            raise serializers.ValidationError(f"You must be {settings.MINIMUM_AGE} or older to join.")
        return value

    def validate_accept_terms(self, value):
        if not value:
            raise serializers.ValidationError("Accept the terms to create an account.")
        return value


class RegisterInput(JoinInput):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(max_length=128, trim_whitespace=False)

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("An account already uses that email.")
        return value

    def validate(self, data):
        probe = User(email=data["email"], handle=data["handle"], display_name=data["display_name"])
        try:
            validate_password(data["password"], probe)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return data


class RegisterView(PublicForm):
    def post(self, request):
        form = RegisterInput(data=request.data)
        form.is_valid(raise_exception=True)
        data = dict(form.validated_data)
        data.pop("accept_terms")
        try:
            with transaction.atomic():
                now = timezone.now()
                user = User.objects.create_user(
                    terms_accepted_at=now, email_verified_at=now if settings.AUTO_CONFIRM_EMAIL else None, **data)
        except IntegrityError as exc:
            raise Conflict("That email or username was just taken.") from exc
        if not user.email_verified_at:
            services.send_verification(user)
        login(request, user)
        return Response(me(user), status=201)


class LoginView(PublicForm):
    def post(self, request):
        user = authenticate(
            request, username=str(request.data.get("email", "")).lower(), password=str(request.data.get("password", ""))
        )
        if not user:
            raise serializers.ValidationError("That email and password do not match.")
        login(request, user)
        return Response(me(user))


class OptionsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"google": google.enabled()})


def to_site(path, **query):
    response = HttpResponseRedirect(f"{settings.WEB_ORIGIN}{path}" + (f"?{urlencode(query)}" if query else ""))
    response["Cache-Control"] = "no-store"
    return response


def google_login(request, user):
    request.session.pop(google.PENDING, None)
    login(request, user)
    request.session[google.FRESH] = time.time()


class GoogleStartView(PublicForm):
    throttle_scope = "google"

    def get(self, request):
        if not google.enabled():
            raise Http404
        response = HttpResponseRedirect(google.begin(request, request.query_params.get("next", "/")))
        response["Cache-Control"] = "no-store"
        return response


class GoogleCallbackView(PublicForm):
    throttle_scope = "google"

    def get(self, request):
        if not google.enabled():
            raise Http404
        try:
            who, next_path = google.finish(request)
        except google.GoogleProblem as problem:
            return to_site("/login", google="cancelled" if str(problem) == "cancelled" else "failed")
        user = User.objects.filter(google_sub=who["sub"]).first()
        if user and not user.is_active:
            return to_site("/login", google="failed")
        if user:
            google_login(request, user)
            return to_site(next_path)
        request.session[google.PENDING] = who
        return to_site("/google")


class GooglePending(PublicForm):
    def who(self, request):
        who = google.pending(request)
        if not who:
            raise Conflict("That took too long. Continue with Google again.")
        return who


class GooglePendingView(GooglePending):
    throttle_scope = "google"

    def get(self, request):
        who = self.who(request)
        return Response({"email": who["email"], "name": who["name"], "next": who["next"],
                         "has_account": User.objects.filter(email=who["email"]).exists()})


class GoogleJoinView(GooglePending):
    def post(self, request):
        who = self.who(request)
        form = JoinInput(data=request.data)
        form.is_valid(raise_exception=True)
        data = dict(form.validated_data)
        data.pop("accept_terms")
        now = timezone.now()
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    who["email"], google_sub=who["sub"], terms_accepted_at=now, email_verified_at=now, **data)
        except IntegrityError as exc:
            raise Conflict("That email or username was just taken.") from exc
        google_login(request, user)
        return Response(me(user), status=201)


class GoogleLinkView(GooglePending):
    """The email already has an account here. Its password proves both belong to the same person.

    Linking on the email alone would let someone register another person's address first,
    then share the account once the real owner arrives through Google.
    """

    def post(self, request):
        who = self.who(request)
        user = authenticate(request, username=who["email"], password=str(request.data.get("password", "")))
        if not user:
            raise serializers.ValidationError({"password": "That password is not right."})
        user.google_sub = who["sub"]
        user.email_verified_at = user.email_verified_at or timezone.now()
        try:
            with transaction.atomic():
                user.save(update_fields=["google_sub", "email_verified_at"])
        except IntegrityError as exc:
            raise Conflict("That Google account is already used here.") from exc
        google_login(request, user)
        return Response(me(user))


def confirm_identity(request, password, field):
    """Before a serious change: the password, or a fresh Google sign-in for people without one."""
    if request.user.has_usable_password():
        if not request.user.check_password(str(password or "")):
            raise serializers.ValidationError({field: "That password is not right."})
    elif not google.recently_confirmed(request):
        raise Conflict("Confirm it is you with Google first.", confirm_google=True)


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response(status=204)


class ForgotView(PublicForm):
    def post(self, request):
        user = User.objects.filter(email=str(request.data.get("email", "")).lower(), is_active=True).first()
        if user:
            services.send_password_reset(user)
        # Same answer either way, so this cannot be used to find out who has an account.
        return Response({"ok": True})


class ResetView(PublicForm):
    def post(self, request):
        user = services.user_from_uid(str(request.data.get("uid", "")))
        if not user or not services.password_tokens.check_token(user, str(request.data.get("token", ""))):
            raise serializers.ValidationError("This link has expired. Ask for a new one.")
        password = str(request.data.get("password", ""))
        validate_password(password, user)
        user.set_password(password)
        user.save(update_fields=["password"])
        services.end_sessions(user)
        return Response({"ok": True})


class VerifyView(PublicForm):
    def post(self, request):
        user = services.user_from_uid(str(request.data.get("uid", "")))
        if not user or not services.email_tokens.check_token(user, str(request.data.get("token", ""))):
            raise serializers.ValidationError("This link has expired or was already used.")
        user.email_verified_at = timezone.now()
        user.save(update_fields=["email_verified_at"])
        return Response({"ok": True})


class ResendView(APIView):
    throttle_scope = "auth"

    def post(self, request):
        if not request.user.email_verified_at:
            services.send_verification(request.user)
        return Response({"ok": True})


class ProfileInput(serializers.Serializer):
    display_name = serializers.CharField(max_length=60)
    bio = serializers.CharField(max_length=200, allow_blank=True)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class MeView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else super().get_permissions()

    def get(self, request):
        return Response(me(request.user) if request.user.is_authenticated else None)

    def patch(self, request):
        form = ProfileInput(data=request.data, partial=True)
        form.is_valid(raise_exception=True)
        for key, value in form.validated_data.items():
            setattr(request.user, key, value)
        request.user.save(update_fields=list(form.validated_data))
        return Response(me(request.user))

    def delete(self, request):
        confirm_identity(request, request.data.get("password"), "password")
        services.delete_account(request.user)
        logout(request)
        return Response(status=204)


class PasswordView(APIView):
    throttle_scope = "auth"

    def post(self, request):
        user = request.user
        confirm_identity(request, request.data.get("current"), "current")
        password = str(request.data.get("password", ""))
        validate_password(password, user)
        user.set_password(password)
        user.save(update_fields=["password"])
        services.end_sessions(user)
        update_session_auth_hash(request, user)
        return Response({"ok": True})


class PersonView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, handle):
        user = get_person(handle, request.user)
        viewer = request.user
        signed_in = viewer.is_authenticated
        return Response({
            **person(user),
            "bio": user.bio,
            "joined": user.created_at,
            "followers": user.followers.count(),
            "originals": user.assets.filter(withdrawn_at=None, hidden_at=None, corrected_to=None).count(),
            "is_me": signed_in and viewer == user,
            "following": signed_in and Follow.objects.filter(follower=viewer, followed=user).exists(),
            "blocked": signed_in and Block.objects.filter(blocker=viewer, blocked=user).exists(),
        })


class FollowView(APIView):
    def post(self, request, handle):
        user = get_person(handle, request.user)
        if user == request.user or request.user.has_block_with(user):
            raise Conflict("You cannot follow this account.")
        _, created = Follow.objects.get_or_create(follower=request.user, followed=user)
        if created:
            notify(user, "social", f"{request.user.display_name} followed you", f"/u/{request.user.handle}", request.user)
        return Response({"following": True})

    def delete(self, request, handle):
        Follow.objects.filter(follower=request.user, followed__handle=handle).delete()
        return Response({"following": False})


class BlockView(APIView):
    @transaction.atomic
    def post(self, request, handle):
        user = get_person(handle, request.user)
        if user == request.user:
            raise Conflict("You cannot block yourself.")
        Block.objects.get_or_create(blocker=request.user, blocked=user)
        Follow.objects.filter(follower=user, followed=request.user).delete()
        Follow.objects.filter(follower=request.user, followed=user).delete()
        return Response({"blocked": True})

    def delete(self, request, handle):
        Block.objects.filter(blocker=request.user, blocked__handle=handle).delete()
        return Response({"blocked": False})


class BlockListView(APIView):
    def get(self, request):
        return Response([person(b.blocked) for b in request.user.blocks.select_related("blocked")])


class NotificationsView(APIView):
    def get(self, request):
        items = Notification.objects.filter(recipient=request.user).select_related("actor")[:100]
        return Response([
            {"id": n.id, "kind": n.kind, "text": n.text, "link": n.link, "read": bool(n.read_at),
             "actor": person(n.actor) if n.actor else None, "created_at": n.created_at}
            for n in items
        ])

    def post(self, request):
        request.user.notifications.filter(read_at=None).update(read_at=timezone.now())
        return Response({"unread": 0})
