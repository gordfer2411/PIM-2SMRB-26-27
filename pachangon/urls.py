from django.contrib import admin
from django.urls import include, path, re_path

from allauth.account import views as account_views

urlpatterns = [
    path('admin/', admin.site.urls),
    re_path(
        r'^accounts/confirm-email/(?P<key>[-:\w]+)/$',
        account_views.confirm_email,
        name='account_confirm_email',
    ),
    path(
        'accounts/',
        include('allauth.socialaccount.providers.google.urls'),
    ),
    path(
        'accounts/3rdparty/',
        include('allauth.socialaccount.urls'),
    ),
    path('', include('principal.urls')),
]