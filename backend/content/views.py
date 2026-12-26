import re

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.http import content_disposition_header
from rest_framework import serializers
from rest_framework.pagination import CursorPagination
from rest_framework.parsers import BaseParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.views import get_person, person
from core.api import Forbidden
from core.files import store
from core.services import audit, notify
from rights.models import Answer, LineageEdge, Purpose

from . import services, storage
from .models import Asset, Comment, Like, MediaFile, Post, Report
from .present import asset_brief, passport, post_info, with_reuse_count

POST_RELATED = (
    "author", "media", "asset__creator", "asset__corrected_to",
    "credited_source__creator", "credited_source__corrected_to",
)


class Chunk(BaseParser):
    media_type = "application/octet-stream"

    def parse(self, stream, media_type=None, parser_context=None):
        return stream.read(settings.UPLOAD_CHUNK_BYTES + 1)


# --- uploads -----------------------------------------------------------------


class UploadInput(serializers.Serializer):
    kind = serializers.ChoiceField(MediaFile.Kind.choices)
    size = serializers.IntegerField(min_value=1)


class UploadsView(APIView):
    throttle_scope = "write"

    def post(self, request):
        form = UploadInput(data=request.data)
        form.is_valid(raise_exception=True)
        kind, size = form.validated_data["kind"], form.validated_data["size"]
        limit = settings.UPLOAD_MAX_BYTES[kind]
        if size > limit:
            message = f"That file is too big. The limit for {kind} is {limit // settings.MB} MB."
            raise serializers.ValidationError({"size": message})
        pending = request.user.media.filter(state=MediaFile.State.UPLOADING).order_by("-created_at")
        for stale in pending[settings.UPLOAD_MAX_PENDING - 1:]:
            storage.remove_media(stale)
        media = MediaFile.objects.create(owner=request.user, kind=kind, size=size)
        return Response({"id": media.id, "received": 0, "chunk": settings.UPLOAD_CHUNK_BYTES}, status=201)


class UploadView(APIView):
    parser_classes = [Chunk]

    def media(self, request, pk):
        return get_object_or_404(MediaFile, pk=pk, owner=request.user)

    def get(self, request, pk):
        media = self.media(request, pk)
        return Response({"id": media.id, "received": media.received, "state": media.state})

    def put(self, request, pk):
        try:
            offset = int(request.query_params["offset"])
        except (KeyError, ValueError) as exc:
            raise serializers.ValidationError("Say where this piece starts.") from exc
        if len(request.data) > settings.UPLOAD_CHUNK_BYTES:
            raise serializers.ValidationError("That piece is too big.")
        media = storage.append_chunk(self.media(request, pk), offset, request.data)
        return Response({"id": media.id, "received": media.received, "state": media.state})


class UploadFinishView(APIView):
    def post(self, request, pk):
        media = storage.finish(get_object_or_404(MediaFile, pk=pk, owner=request.user))
        match = services.existing_original(media)
        return Response({
            "id": media.id, "kind": media.kind, "duration": media.duration, "url": f"/api/v1/media/{media.id}",
            "existing": asset_brief(match) if match else None,
        })


class MediaFileView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = []

    def get(self, request, pk):
        media = get_object_or_404(MediaFile, pk=pk, state=MediaFile.State.READY)
        if media.owner != request.user and not Post.objects.visible_to(request.user).filter(media=media).exists():
            raise Http404
        return serve(request, media.public_key, media.mime)


def serve(request, key, mime, download_name=None):
    """Send a file, honouring Range so audio and video can seek (Safari needs this)."""
    try:
        size = store().size(key)
    except FileNotFoundError as exc:
        raise Http404 from exc
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", request.headers.get("Range", ""))
    if match and any(match.groups()) and not download_name:
        first, last = match.groups()
        start = int(first) if first else max(size - int(last), 0)
        end = min(int(last), size - 1) if first and last else size - 1
        if start > end:
            response = HttpResponse(status=416)
            response["Content-Range"] = f"bytes */{size}"
            return response
        end = min(end, start + 4 * settings.MB - 1)
        response = HttpResponse(store().read(key, start, end + 1), status=206, content_type=mime)
        response["Content-Range"] = f"bytes {start}-{end}/{size}"
    else:
        step = 4 * settings.MB
        response = StreamingHttpResponse(
            (store().read(key, at, min(at + step, size)) for at in range(0, size, step)), content_type=mime)
        response["Content-Length"] = size
        if download_name:
            response["Content-Disposition"] = content_disposition_header(True, download_name)
    response["Accept-Ranges"] = "bytes"
    response["Cache-Control"] = "private, no-store" if download_name else "private, max-age=300"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response


# --- posts -------------------------------------------------------------------


class TermsInput(serializers.Serializer):
    remix = serializers.ChoiceField(Answer.choices)
    commercial = serializers.ChoiceField(Answer.choices)
    adverts = serializers.ChoiceField(Answer.choices)


class RegistrationInput(serializers.Serializer):
    title = serializers.CharField(max_length=120)
    includes_others_work = serializers.BooleanField()
    others_work_note = serializers.CharField(max_length=500, allow_blank=True, default="")
    earlier_url = serializers.RegexField(r"^https?://", max_length=500, allow_blank=True, default="")
    earlier_date = serializers.DateField(allow_null=True, default=None)
    declaration = serializers.BooleanField()
    terms = TermsInput()

    def validate_declaration(self, value):
        if not value:
            raise serializers.ValidationError("Confirm that you made this before you register it.")
        return value

    def validate_earlier_date(self, value):
        if value and value > timezone.now().date():
            raise serializers.ValidationError("That date is in the future.")
        return value

    def validate(self, data):
        if data["includes_others_work"] and not data["others_work_note"]:
            raise serializers.ValidationError({"others_work_note": "Say whose work is included, and where it is from."})
        return data


class PostInput(serializers.Serializer):
    text = serializers.CharField(max_length=2000, allow_blank=True, default="")
    media = serializers.UUIDField(allow_null=True, default=None)
    visibility = serializers.ChoiceField(Post.Visibility.choices, default=Post.Visibility.PUBLIC)
    registration = RegistrationInput(allow_null=True, default=None)
    source = serializers.CharField(allow_null=True, default=None)
    purpose = serializers.ChoiceField(Purpose.choices, default=Purpose.PERSONAL)


class Feed(CursorPagination):
    page_size = 20
    ordering = ("-created_at", "-id")


def get_asset(hcid):
    return get_object_or_404(Asset.objects.select_related("creator", "corrected_to"), hcid=hcid.upper())


class PostsView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else super().get_permissions()

    def get_throttles(self):
        self.throttle_scope = "write" if self.request.method == "POST" else None
        return super().get_throttles()

    def get(self, request):
        posts = Post.objects.visible_to(request.user).select_related(*POST_RELATED)
        if handle := request.query_params.get("author"):
            posts = posts.filter(author=get_person(handle, request.user))
        elif request.query_params.get("following") and request.user.is_authenticated:
            posts = posts.filter(author__followers__follower=request.user)
        pages = Feed()
        page = pages.paginate_queryset(posts, request, view=self)
        following = pages.get_next_link()
        return Response({
            "posts": [post_info(p, request.user) for p in page],
            "next": following.split("?", 1)[1] if following else None,
        })

    def post(self, request):
        form = PostInput(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        media = None
        if data["media"]:
            media = MediaFile.objects.filter(
                pk=data["media"], owner=request.user, state=MediaFile.State.READY).first()
            if not media:
                raise serializers.ValidationError({"media": "Finish uploading the file first."})
        source = get_asset(data["source"]) if data["source"] else None
        post, copy_of = services.publish(
            request.user, text=data["text"], media=media, visibility=data["visibility"],
            registration=data["registration"], source=source, purpose=data["purpose"],
        )
        return Response({
            **post_info(post, request.user), "existing": asset_brief(copy_of) if copy_of else None
        }, status=201)


def get_post(request, pk):
    return get_object_or_404(Post.objects.visible_to(request.user).select_related(*POST_RELATED), pk=pk)


class PostView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        return Response(post_info(get_post(request, pk), request.user))

    @transaction.atomic
    def delete(self, request, pk):
        post = get_post(request, pk)
        if post.author != request.user:
            raise Forbidden("Only the author can delete this post.")
        post.deleted_at = timezone.now()
        post.save(update_fields=["deleted_at"])
        if post.asset and post.asset.withdrawn_at is None:
            # The passport and its history stay. New reuses stop and the file is no longer shown.
            Asset.objects.filter(pk=post.asset_id).update(withdrawn_at=timezone.now())
            audit(request.user, "asset.withdrawn", post.asset.hcid)
        elif post.media and not post.asset:
            storage.remove_media(post.media)
        return Response(status=204)


class LikeView(APIView):
    def post(self, request, pk):
        post = get_post(request, pk)
        _, created = Like.objects.get_or_create(post=post, user=request.user)
        if created:
            notify(post.author, "social", f"{request.user.display_name} liked your post", f"/p/{post.id}", request.user)
        return Response({"liked": True, "likes": post.likes.count()})

    def delete(self, request, pk):
        post = get_post(request, pk)
        Like.objects.filter(post=post, user=request.user).delete()
        return Response({"liked": False, "likes": post.likes.count()})


class CommentInput(serializers.Serializer):
    text = serializers.CharField(max_length=500)


def comment_info(comment, viewer):
    mine = viewer.is_authenticated and viewer in (comment.author, comment.post.author)
    return {"id": comment.id, "author": person(comment.author), "text": comment.text,
            "created_at": comment.created_at, "can_delete": mine}


class CommentsView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else super().get_permissions()

    def get(self, request, pk):
        comments = get_post(request, pk).comments.select_related("author", "post__author")
        if request.user.is_authenticated:
            comments = comments.exclude(author__in=request.user.blocked_ids())
        return Response([comment_info(c, request.user) for c in comments[:200]])

    def post(self, request, pk):
        if not request.user.email_verified_at:
            raise Forbidden("Confirm your email before you comment.")
        post = get_post(request, pk)
        form = CommentInput(data=request.data)
        form.is_valid(raise_exception=True)
        comment = Comment.objects.create(post=post, author=request.user, text=form.validated_data["text"])
        notify(post.author, "social", f"{request.user.display_name} commented on your post", f"/p/{post.id}", request.user)
        return Response(comment_info(comment, request.user), status=201)


class CommentView(APIView):
    def delete(self, request, pk):
        comment = get_object_or_404(Comment, pk=pk)
        if request.user not in (comment.author, comment.post.author):
            raise Http404
        comment.delete()
        return Response(status=204)


class ReportInput(serializers.Serializer):
    reason = serializers.ChoiceField(Report.Reason.choices)
    note = serializers.CharField(max_length=500, allow_blank=True, default="")


class ReportView(APIView):
    throttle_scope = "write"

    def post(self, request, pk):
        post = get_post(request, pk)
        form = ReportInput(data=request.data)
        form.is_valid(raise_exception=True)
        Report.objects.update_or_create(
            post=post, reporter=request.user, defaults={**form.validated_data, "resolved_at": None, "resolved_by": None})
        return Response({"ok": True}, status=201)


# --- works -------------------------------------------------------------------


class PassportView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, hcid):
        return Response(passport(get_asset(hcid), request.user))


class LineageView(APIView):
    """The family tree around a work: everything above it and everything made from it."""

    permission_classes = [AllowAny]
    LIMIT = 200

    def get(self, request, hcid):
        start = get_asset(hcid)
        nodes, queue = {start.pk: start}, [start.pk]
        active = LineageEdge.objects.exclude(status=LineageEdge.Status.REMOVED).select_related(
            "source__creator", "source__corrected_to", "derivative__creator", "derivative__corrected_to")
        links = {}
        while queue and len(nodes) < self.LIMIT:
            batch, queue = queue, []
            for edge in active.filter(Q(source__in=batch) | Q(derivative__in=batch))[: self.LIMIT]:
                links[edge.pk] = edge
                for work in (edge.source, edge.derivative):
                    if work.pk not in nodes:
                        nodes[work.pk] = work
                        queue.append(work.pk)
        return Response({
            "works": [asset_brief(w) for w in nodes.values()],
            "links": [{"source": e.source.hcid, "derivative": e.derivative.hcid, "status": e.status}
                      for e in links.values()],
        })


class DiscoverView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        query = request.query_params.get("q", "").strip()[:100]
        kind = request.query_params.get("kind", "")
        assets = Asset.objects.filter(withdrawn_at=None, hidden_at=None).select_related("creator", "corrected_to")
        people = User.objects.filter(deleted_at=None)
        if request.user.is_authenticated:
            blocked = request.user.blocked_ids()
            assets, people = assets.exclude(creator__in=blocked), people.exclude(pk__in=blocked)
        if kind in MediaFile.Kind.values:
            assets = assets.filter(kind=kind)
        if owner := request.query_params.get("by"):
            holder = get_person(owner, request.user)
            assets = assets.filter(Q(creator=holder, corrected_to=None) | Q(corrected_to=holder))
        if query:
            name = query.lstrip("@")
            assets = assets.filter(
                Q(title__icontains=query) | Q(hcid__iexact=query) | Q(creator__handle__icontains=name))
            people = people.filter(Q(handle__icontains=name) | Q(display_name__icontains=name))
            assets = assets.order_by("-registered_at")
        else:
            reuses = Count("derivative_edges", filter=~Q(derivative_edges__status="removed"))
            assets = assets.annotate(n=reuses).order_by("-n", "-registered_at")
            people = people.none()
        return Response({
            "works": [with_reuse_count(a) for a in assets[:30]],
            "people": [person(p) for p in people.order_by("handle")[:20]],
        })
