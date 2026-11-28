from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from .models import Comment, Like, Post


def actualite_home(request):
    locale = request.path.strip('/').split('/', 1)[0]
    return redirect(f'{settings.FRONTEND_BASE_URL}/{locale}/actualite/')


@login_required
@require_POST
def like_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    emoji = request.POST.get('emoji', '👍')
    if emoji not in {'👍', '❤️', '😂', '😮', '😢', '😡'}:
        return JsonResponse({'success': False, 'error': 'Réaction invalide.'}, status=400)
    like = Like.objects.filter(user=request.user, post=post).first()
    if like and like.emoji == emoji:
        like.delete()
        liked = False
        selected_emoji = '👍'
    else:
        if like:
            like.emoji = emoji
            like.save(update_fields=['emoji'])
        else:
            Like.objects.create(user=request.user, post=post, emoji=emoji)
        liked = True
        selected_emoji = emoji
    return JsonResponse({
        'success': True,
        'liked': liked,
        'emoji': selected_emoji,
        'likes_count': post.likes.count(),
    })


@login_required
@require_POST
def add_comment(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    content = request.POST.get('content', '').strip()
    if not content:
        return JsonResponse({'success': False, 'error': 'Le commentaire est vide.'}, status=400)
    comment = Comment.objects.create(post=post, author=request.user, content=content)
    return JsonResponse({'success': True, 'comment_id': comment.pk}, status=201)


def share_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    return JsonResponse({'success': True, 'post_id': post.pk})
