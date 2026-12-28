"""Signed-out visitors may read essays and public lists, but not write them."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from movie_csv.models import Collection, VideoEssay

User = get_user_model()

ESSAY = {
    "title": "An essay",
    "youtube_url": "https://www.youtube.com/watch?v=abc123def45",
    "thumbnail": "https://i.ytimg.com/vi/abc123def45/hqdefault.jpg",
    "views": 1,
    "channel_name": "A channel",
    "channel_url": "https://www.youtube.com/@channel",
}

ESSAY_URLS = ["/api/VideoEssays/", "/api/fetch/"]


class PublicWriteTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_signed_out_cannot_create_an_essay(self):
        for url in ESSAY_URLS:
            with self.subTest(url=url):
                response = self.client.post(url, ESSAY, format="json")
                self.assertIn(response.status_code, (401, 403))
        self.assertEqual(VideoEssay.objects.count(), 0)

    def test_signed_out_cannot_create_a_list(self):
        response = self.client.post("/api/collections/", {"name": "Spam"}, format="json")
        self.assertIn(response.status_code, (401, 403))
        self.assertEqual(Collection.objects.count(), 0)

    def test_signed_out_can_still_read(self):
        for url in ESSAY_URLS + ["/api/collections/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_signed_in_can_still_create(self):
        self.client.force_authenticate(User.objects.create(username="user_2writer"))
        self.assertEqual(self.client.post(ESSAY_URLS[0], ESSAY, format="json").status_code, 201)
        response = self.client.post("/api/collections/", {"name": "Mine"}, format="json")
        self.assertEqual(response.status_code, 201, response.content)
