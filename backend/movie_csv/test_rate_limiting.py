"""API rate limits (SPEC-rate-limiting.md). Rates are lowered so a test makes a few requests,
not dozens. The search endpoint keeps its own limiter, covered in test_youtube_search.py."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from rest_framework.settings import api_settings
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

User = get_user_model()

PUBLIC_URL = "/api/collections/"


def low_rates(**rates):
    return patch.dict(SimpleRateThrottle.THROTTLE_RATES, rates)


class RateLimitTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client = APIClient()

    def _get(self, **meta):
        return self.client.get(PUBLIC_URL, **meta)

    def test_configured_rates(self):
        self.assertEqual(
            api_settings.DEFAULT_THROTTLE_RATES,
            {"anon": "60/min", "user": "300/min", "writes": "30/min", "age_confirmation": "10/min"},
        )

    def test_anonymous_over_the_limit_gets_429_with_retry_after(self):
        with low_rates(anon="2/min"):
            self.assertEqual([self._get().status_code for _ in range(2)], [200, 200])
            response = self._get()
        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response)

    def test_anonymous_limit_is_per_ip(self):
        with low_rates(anon="1/min"):
            self._get(HTTP_X_FORWARDED_FOR="203.0.113.1")
            self.assertEqual(self._get(HTTP_X_FORWARDED_FOR="203.0.113.1").status_code, 429)
            self.assertEqual(self._get(HTTP_X_FORWARDED_FOR="203.0.113.2").status_code, 200)

    def test_spoofed_first_forwarded_entry_does_not_change_the_key(self):
        with low_rates(anon="1/min"):
            self._get(HTTP_X_FORWARDED_FOR="198.51.100.1, 203.0.113.1")
            response = self._get(HTTP_X_FORWARDED_FOR="198.51.100.2, 203.0.113.1")
        self.assertEqual(response.status_code, 429)

    def test_signed_in_limit_is_per_user_not_per_ip(self):
        first = User.objects.create(username="user_2first")
        second = User.objects.create(username="user_2second")
        with low_rates(anon="1/min", user="2/min"):
            self.client.force_authenticate(first)
            self.assertEqual([self._get().status_code for _ in range(3)], [200, 200, 429])
            self.client.force_authenticate(second)
            self.assertEqual(self._get().status_code, 200)

    def test_writes_are_limited_but_reads_are_not(self):
        self.client.force_authenticate(User.objects.create(username="user_2writer"))
        with low_rates(writes="2/min"):
            statuses = [
                self.client.post(PUBLIC_URL, {"name": f"L{i}"}, format="json").status_code
                for i in range(3)
            ]
            self.assertEqual(statuses, [201, 201, 429])
            self.assertEqual(self._get().status_code, 200)

    def test_every_write_endpoint_shares_the_write_limit(self):
        self.client.force_authenticate(User.objects.create(username="user_2writer"))
        missing = "00000000-0000-0000-0000-000000000000"
        urls = [
            "/api/logList/",
            "/api/userLogs/",
            f"/api/logList/{missing}/comment/",
            "/api/users/999999/follow/",
            PUBLIC_URL,
        ]
        for url in urls:
            with self.subTest(url=url), low_rates(writes="1/min"):
                cache.clear()
                self.client.post("/api/users/999999/follow/", {}, format="json")
                self.assertEqual(self.client.post(url, {}, format="json").status_code, 429)

    def test_age_confirmation_is_limited(self):
        self.client.force_authenticate(User.objects.create(username="user_2age"))
        with low_rates(age_confirmation="2/min"):
            statuses = [self.client.post("/api/users/age-confirmation/").status_code for _ in range(3)]
        self.assertEqual(statuses, [200, 200, 429])
