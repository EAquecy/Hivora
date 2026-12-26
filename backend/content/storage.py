"""Private file storage and the checks every upload goes through."""
import hashlib
import json
import shutil
import subprocess

from django.conf import settings
from django.db import transaction
from PIL import Image, ImageOps
from rest_framework.exceptions import ValidationError

from .models import MediaFile

Image.MAX_IMAGE_PIXELS = 50_000_000
IMAGE_FORMATS = {"JPEG", "PNG", "WEBP", "GIF"}
# ffprobe container name -> (served type, ffmpeg output format)
CONTAINERS = {
    "video": {"mov": ("video/mp4", "mp4"), "matroska": ("video/webm", "webm")},
    "audio": {
        "mp3": ("audio/mpeg", "mp3"),
        "wav": ("audio/wav", "wav"),
        "ogg": ("audio/ogg", "ogg"),
        "mov": ("audio/mp4", "mp4"),
        "matroska": ("audio/webm", "webm"),
    },
}


class BadFile(Exception):
    pass


def append_chunk(media, offset, data):
    """Add the next piece of an upload. Sending a piece twice is harmless."""
    with transaction.atomic():
        media = MediaFile.objects.select_for_update().get(pk=media.pk)
        if media.state != MediaFile.State.UPLOADING:
            raise ValidationError("This upload has already finished.")
        if offset == media.received:
            if offset + len(data) > media.size:
                raise ValidationError("The file is larger than it said it was.")
            media.folder.mkdir(parents=True, exist_ok=True)
            with open(media.original_path, "r+b" if media.original_path.exists() else "wb") as handle:
                handle.seek(offset)
                handle.write(data)
                handle.truncate()
            media.received += len(data)
            media.save(update_fields=["received"])
    # A wrong offset is not an error: the reply tells the browser where to resume.
    return media


def finish(media):
    with transaction.atomic():
        media = MediaFile.objects.select_for_update().get(pk=media.pk)
        if media.state == MediaFile.State.READY:
            return media
        if media.state != MediaFile.State.UPLOADING or media.received != media.size:
            raise ValidationError("The upload is not complete yet.")
        with open(media.original_path, "rb") as handle:
            media.sha256 = hashlib.file_digest(handle, "sha256").hexdigest()
        problem = None
        try:
            if media.kind == MediaFile.Kind.IMAGE:
                media.mime = process_image(media)
            else:
                media.mime, media.duration = process_av(media)
            media.state = MediaFile.State.READY
        except BadFile as exc:
            problem = str(exc)
            media.state = MediaFile.State.REJECTED
        media.save()
    if problem:
        shutil.rmtree(media.folder, ignore_errors=True)
        raise ValidationError(problem)
    return media


def process_image(media):
    try:
        with Image.open(media.original_path) as image:
            if image.format not in IMAGE_FORMATS:
                raise BadFile("Use a JPEG, PNG, WebP or GIF image.")
            image = ImageOps.exif_transpose(image)
            image.thumbnail((2048, 2048))
            image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
            image.info = {}
            image.save(media.public_path, "WEBP", quality=88)
    except BadFile:
        raise
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise BadFile("That image could not be opened. Try saving it again as a JPEG or PNG.") from exc
    return "image/webp"


def process_av(media):
    message = "That file could not be read as audio or video. Try MP4, WebM, MP3, M4A, WAV or OGG."
    probe = _run([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_entries",
        "format=format_name,duration:stream=codec_type:stream_disposition=attached_pic", "-of", "json",
        str(media.original_path),
    ], message)
    info = json.loads(probe)
    names = info.get("format", {}).get("format_name", "").split(",")
    streams = {
        s["codec_type"] for s in info.get("streams", [])
        if "codec_type" in s and not s.get("disposition", {}).get("attached_pic")
    }
    known = next((CONTAINERS[media.kind][n] for n in names if n in CONTAINERS[media.kind]), None)
    if not known or media.kind not in streams or (media.kind == "audio" and "video" in streams):
        raise BadFile(message)
    mime, fmt = known
    # Copy the streams without re-encoding, dropping location, device and cover-art metadata.
    command = ["ffmpeg", "-v", "error", "-y", "-protocol_whitelist", "file", "-i", str(media.original_path)]
    command += ["-map", "0:v:0", "-map", "0:a:0?"] if media.kind == "video" else ["-map", "0:a:0"]
    command += ["-c", "copy", "-map_metadata", "-1", "-map_chapters", "-1"]
    command += ["-movflags", "+faststart"] if fmt == "mp4" else []
    _run([*command, "-f", fmt, str(media.public_path)], message)
    # Browser recordings often carry no length until they are re-wrapped, so measure the result.
    measured = json.loads(_run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(media.public_path)
    ], message))
    try:
        duration = float(measured["format"]["duration"])
    except (KeyError, ValueError) as exc:
        raise BadFile(message) from exc
    limit = settings.UPLOAD_MAX_SECONDS[media.kind]
    if duration > limit:
        raise BadFile(f"That is too long. The limit for {media.kind} is {limit // 60} minutes.")
    return mime, duration


def _run(command, message):
    try:
        return subprocess.run(command, capture_output=True, check=True, timeout=60).stdout
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise BadFile(message) from exc


def remove_media(media):
    media.state = MediaFile.State.REMOVED
    media.save(update_fields=["state"])
    transaction.on_commit(lambda: shutil.rmtree(media.folder, ignore_errors=True))
