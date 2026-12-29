from .base import BaseBuilder
from .cards import CardsMixin
from .home import HomeMixin
from .music import MusicMixin
from .video import VideoMixin
from .content import ContentMixin


class Builder(HomeMixin, MusicMixin, VideoMixin, ContentMixin, CardsMixin, BaseBuilder):
    pass
