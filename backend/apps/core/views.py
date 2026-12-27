from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from django.contrib.auth import authenticate, login, update_session_auth_hash
from django.contrib.auth import logout as django_logout
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from apps.core.models import User
from apps.core.serializers import *
from apps.core.permissions import IsSuperuser
from apps.core.throttling import IPScopedRateThrottle


@method_decorator(csrf_protect, name="dispatch")
class AuthViewSet(viewsets.ViewSet):
    permission_classes = [AllowAny]
    throttle_classes = [IPScopedRateThrottle]

    def get_throttles(self):
        self.throttle_scope = "login" if self.action == "create" else None
        return super().get_throttles()

    @action(detail=False, methods=["get"])
    def csrf(self, request):
        return Response({'csrf_token': get_token(request)})

    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated])
    def logout(self, request):
        django_logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def create(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate(
            username=serializer.validated_data['username'],
            password=serializer.validated_data['password']
        )
        if not user:
            raise AuthenticationFailed('Invalid username and/or password.')
        login(request, user)
        serializer = UserReadSerializer(user)
        return Response(serializer.data, status=status.HTTP_200_OK)


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    permission_classes = [IsAuthenticated]
    serializer_class = UserReadSerializer
    throttle_classes = [IPScopedRateThrottle]

    def get_throttles(self):
        self.throttle_scope = "registration" if self.action == "create" else None
        return super().get_throttles()

    def get_serializer_class(self):
        if self.action == "change_password":
            return ChangePasswordSerializer

        if self.action == "me":
            if self.request.method == "GET":
                return UserReadSerializer
            return UserUpdateSerializer

        if self.action == "create":
            return UserCreateSerializer
        if self.action == "update":
            return UserUpdateSerializer
        return UserReadSerializer

    def get_permissions(self):
        if self.action == "create":
            return [AllowAny()]
        if self.action in {"me", "change_password"}:
            return [IsAuthenticated()]
        return [IsSuperuser()]

    @action(detail=False, methods=["get", "put"])
    def me(self, request):
        if request.method == "PUT":
            serializer = self.get_serializer(instance=request.user, data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save()
        else:
            serializer = self.get_serializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path="me/change-password")
    def change_password(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])

        update_session_auth_hash(request, user)
        return Response(status=status.HTTP_204_NO_CONTENT)
