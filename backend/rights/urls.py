from django.urls import path, re_path

from . import views

urlpatterns = [
    path("works/<str:hcid>/reuse", views.ReuseCheckView.as_view()),
    path("works/<str:hcid>/licence", views.LicenceView.as_view()),
    path("works/<str:hcid>/request", views.RequestPermissionView.as_view()),
    path("licence-requests/<uuid:pk>", views.AnswerRequestView.as_view()),
    path("permissions/<int:pk>/accept", views.AcceptPermissionView.as_view()),
    path("rights", views.RightsView.as_view()),
    path("reported-uses", views.ReportedUsesView.as_view()),
    path("reported-uses/<uuid:pk>", views.ReportedUseView.as_view()),
    path("claims", views.ClaimsView.as_view()),
    path("claims/<str:ref>", views.ClaimView.as_view()),
    path("claims/<str:ref>/evidence", views.EvidenceListView.as_view()),
    re_path(r"^claims/(?P<ref>[\w-]+)/(?P<action>respond|appeal|withdraw)$", views.ClaimActionView.as_view()),
    path("evidence/<uuid:pk>", views.EvidenceFileView.as_view()),
    path("staff/unlock", views.StaffUnlockView.as_view()),
    path("staff/queue", views.StaffQueueView.as_view()),
    path("staff/claims/<str:ref>", views.StaffClaimView.as_view()),
    re_path(r"^staff/claims/(?P<ref>[\w-]+)/(?P<action>hide|decide)$", views.StaffActionView.as_view()),
    path("staff/reports/<uuid:pk>", views.StaffReportView.as_view()),
]
