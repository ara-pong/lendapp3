from django.db import models


class Post(models.Model):
    name = models.CharField("名前", max_length=50)
    title = models.CharField("タイトル", max_length=100)
    body = models.TextField("本文")
    created_at = models.DateTimeField("投稿日時", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
