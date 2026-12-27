from rest_framework import routers
from apps.core.views import UserViewSet, AuthViewSet

router = routers.DefaultRouter()
router.register('users', UserViewSet, basename='user')
router.register('auth', AuthViewSet, basename='auth')

urlpatterns = []
urlpatterns += router.urls
