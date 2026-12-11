from django.shortcuts import redirect, render

from .forms import PostForm
from .models import Post


def index(request):
    if request.method == "POST":#送信データがある場合、validして保存。
        form = PostForm(request.POST)#送信データをフォームにセット
        if form.is_valid():#検証
            form.save()
            return redirect("board:index")
    else:
        form = PostForm()

    posts = Post.objects.all()#すべての投稿を取得
    return render(request, "board/index.html", {"form": form, "posts": posts})#フォームと投稿をテンプレートに渡す。
