from django.urls import path

from . import views

urlpatterns = [
    path("session/", views.current_session, name="api-session"),
    path("register/", views.register, name="api-register"),
    path("login/", views.sign_in, name="api-login"),
    path("logout/", views.sign_out, name="api-logout"),
    path(
        "password-reset/",
        views.request_password_reset,
        name="api-password-reset",
    ),
    path(
        "password-reset/confirm/",
        views.confirm_password_reset,
        name="api-password-reset-confirm",
    ),
    path("pets/", views.pets, name="api-pets"),
    path("pets/<int:pet_id>/", views.delete_pet, name="api-pet-delete"),
    path(
        "pets/<int:pet_id>/status/",
        views.update_pet_status,
        name="api-pet-status",
    ),
    path(
        "pets/<int:pet_id>/likes/",
        views.toggle_pet_like,
        name="api-pet-like",
    ),
    path(
        "pets/<int:pet_id>/adoptions/",
        views.request_adoption,
        name="api-pet-adoption",
    ),
    path(
        "adoptions/",
        views.adoptions,
        name="api-adoptions",
    ),
    path(
        "my-adoptions/",
        views.my_adoptions,
        name="api-my-adoptions",
    ),
    path(
        "notifications/",
        views.notifications,
        name="api-notifications",
    ),
    path(
        "notifications/<int:notification_id>/read/",
        views.mark_notification_read,
        name="api-notification-read",
    ),
    path(
        "adoptions/<int:adoption_id>/",
        views.update_adoption,
        name="api-adoption-update",
    ),
    path(
        "adoptions/<int:adoption_id>/cancel/",
        views.cancel_adoption,
        name="api-adoption-cancel",
    ),
    path("reports/", views.reports, name="api-reports"),
    path(
        "reports/<int:report_id>/",
        views.review_report,
        name="api-report-review",
    ),
    path("conversations/", views.conversations, name="api-conversations"),
    path("messages/", views.messages, name="api-messages"),
    path("profile/", views.update_profile, name="api-profile"),
    path(
        "profile/photo/",
        views.update_profile_photo,
        name="api-profile-photo",
    ),
    path("pet-stories/", views.pet_stories, name="api-pet-stories"),
    path("videos/", views.pet_videos, name="api-pet-videos"),
    path(
        "videos/<int:video_id>/",
        views.delete_pet_video,
        name="api-pet-video-delete",
    ),
    path("success-stories/", views.success_stories, name="api-success-stories"),
    path(
        "success-stories/<int:history_id>/likes/",
        views.toggle_history_like,
        name="api-success-story-like",
    ),
]
