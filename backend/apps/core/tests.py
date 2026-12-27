from django.contrib.auth import get_user_model
from rest_framework.test import APIClient, APITestCase


class UserProfileTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(
            username="alice", password="Profile-test-784!", email="alice@example.com"
        )
        cls.other = User.objects.create_user(
            username="bob", password="Profile-test-912!", email="bob@example.com"
        )

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        response = self.client.get("/api/v1/auth/csrf/")
        self.csrf_token = response.json()["csrf_token"]
        self.profile = {
            "username": "alice",
            "email": "new@example.com",
            "first_name": "Alice",
            "last_name": "Example",
        }

    def test_get_returns_current_user_as_object(self):
        response = self.client.get("/api/v1/users/me/")

        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.data, dict)
        self.assertEqual(response.data["username"], "alice")
        self.assertNotIn("password", response.data)

    def test_put_updates_only_current_user_profile(self):
        original_password = self.user.password
        response = self.client.put(
            "/api/v1/users/me/",
            {
                **self.profile,
                "id": self.other.pk,
                "password": "replacement",
                "is_staff": True,
                "is_superuser": True,
            },
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.other.refresh_from_db()
        self.assertEqual(self.user.email, "new@example.com")
        self.assertEqual(self.user.first_name, "Alice")
        self.assertEqual(self.user.password, original_password)
        self.assertFalse(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)
        self.assertEqual(self.other.email, "bob@example.com")

    def test_anonymous_requests_are_denied(self):
        client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(client.get("/api/v1/users/me/").status_code, 403)
        self.assertEqual(
            client.put("/api/v1/users/me/", self.profile, format="json").status_code,
            403,
        )

    def test_put_requires_csrf_token(self):
        response = self.client.put(
            "/api/v1/users/me/", self.profile, format="json"
        )

        self.assertEqual(response.status_code, 403)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "alice@example.com")

    def test_invalid_profile_is_not_saved(self):
        for invalid_fields in ({"email": "invalid"}, {"username": "bob"}):
            with self.subTest(invalid_fields=invalid_fields):
                response = self.client.put(
                    "/api/v1/users/me/",
                    {**self.profile, **invalid_fields},
                    format="json",
                    HTTP_X_CSRFTOKEN=self.csrf_token,
                )
                self.assertEqual(response.status_code, 400)
                self.user.refresh_from_db()
                self.assertEqual(self.user.email, "alice@example.com")
                self.assertEqual(self.user.username, "alice")

    def test_standard_user_routes_are_absent(self):
        self.assertEqual(self.client.get("/api/v1/users/").status_code, 404)
        self.assertEqual(
            self.client.post(
                "/api/v1/users/", self.profile, format="json"
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/users/{self.other.pk}/").status_code, 404
        )
        self.assertEqual(
            self.client.delete(f"/api/v1/users/{self.other.pk}/").status_code,
            404,
        )
        self.assertEqual(self.client.get("/api/v1/users/me/me/").status_code, 404)

    def test_me_rejects_other_write_methods(self):
        for method in ("post", "patch", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(
                    "/api/v1/users/me/",
                    {},
                    format="json",
                    HTTP_X_CSRFTOKEN=self.csrf_token,
                )
                self.assertEqual(response.status_code, 405)
