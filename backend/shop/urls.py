from django.urls import path
from .accounts import RegisterView, LoginView, ProfileView, PasswordView
from .sync import SyncPushView, SyncPullView, ProductImageView
from .households import (
    HouseholdView, JoinView, LeaveView, CodeView, RemoveMemberView,
)

urlpatterns = [
    path('auth/register/', RegisterView.as_view()),
    path('auth/login/', LoginView.as_view()),
    path('auth/profile/', ProfileView.as_view()),
    path('auth/password/', PasswordView.as_view()),
    path('household/', HouseholdView.as_view()),
    path('household/join/', JoinView.as_view()),
    path('household/leave/', LeaveView.as_view()),
    path('household/code/', CodeView.as_view()),
    path('household/remove/', RemoveMemberView.as_view()),
    path('sync/push/', SyncPushView.as_view()),
    path('sync/pull/', SyncPullView.as_view()),
    path('sync/image/<uuid:client_id>/', ProductImageView.as_view()),
]