from django.urls import path

from . import views

urlpatterns = [
    path("uploads", views.UploadsView.as_view()),
    path("uploads/<uuid:pk>", views.UploadView.as_view()),
    path("uploads/<uuid:pk>/finish", views.UploadFinishView.as_view()),
    path("media/<uuid:pk>", views.MediaFileView.as_view()),
    path("posts", views.PostsView.as_view()),
    path("posts/<uuid:pk>", views.PostView.as_view()),
    path("posts/<uuid:pk>/like", views.LikeView.as_view()),
    path("posts/<uuid:pk>/comments", views.CommentsView.as_view()),
    path("posts/<uuid:pk>/report", views.ReportView.as_view()),
    path("comments/<uuid:pk>", views.CommentView.as_view()),
    path("discover", views.DiscoverView.as_view()),
    path("works/<str:hcid>", views.PassportView.as_view()),
    path("works/<str:hcid>/lineage", views.LineageView.as_view()),
]
