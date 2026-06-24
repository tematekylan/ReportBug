import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.deps import CurrentUser, DbSession
from app.models import ForumComment, ForumPost, ForumVote, User
from app.schemas import ForumCommentCreate, ForumCommentResponse, ForumPostCreate, ForumPostResponse

router = APIRouter(prefix="/community", tags=["community"])

TAGS = [
    "React", "Next.js", "Python", "FastAPI", "Bug Help",
    "Deployment", "Database", "Performance", "JavaScript", "TypeScript",
]


@router.get("/tags")
async def get_tags():
    return {"tags": TAGS}


@router.get("/posts", response_model=list[ForumPostResponse])
async def list_posts(db: DbSession, tag: str | None = None):
    result = await db.execute(select(ForumPost).order_by(ForumPost.created_at.desc()).limit(50))
    posts = list(result.scalars().all())
    if tag:
        posts = [p for p in posts if p.tags and tag in p.tags]
    out = []
    for p in posts:
        u = await db.get(User, p.user_id)
        out.append(
            ForumPostResponse(
                id=p.id,
                title=p.title,
                body=p.body,
                tags=p.tags,
                upvotes=p.upvotes,
                user_id=p.user_id,
                created_at=p.created_at,
                author_name=u.name if u else None,
            )
        )
    return out


@router.post("/posts", response_model=ForumPostResponse)
async def create_post(body: ForumPostCreate, user: CurrentUser, db: DbSession):
    post = ForumPost(user_id=user.id, title=body.title, body=body.body, tags=body.tags)
    db.add(post)
    await db.flush()
    return ForumPostResponse(
        id=post.id,
        title=post.title,
        body=post.body,
        tags=post.tags,
        upvotes=0,
        user_id=user.id,
        created_at=post.created_at,
        author_name=user.name,
    )


@router.get("/posts/{post_id}", response_model=ForumPostResponse)
async def get_post(post_id: uuid.UUID, db: DbSession):
    post = await db.get(ForumPost, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Not found")
    u = await db.get(User, post.user_id)
    return ForumPostResponse(
        id=post.id,
        title=post.title,
        body=post.body,
        tags=post.tags,
        upvotes=post.upvotes,
        user_id=post.user_id,
        created_at=post.created_at,
        author_name=u.name if u else None,
    )


@router.get("/posts/{post_id}/comments", response_model=list[ForumCommentResponse])
async def list_comments(post_id: uuid.UUID, db: DbSession):
    result = await db.execute(
        select(ForumComment).where(ForumComment.post_id == post_id).order_by(ForumComment.created_at)
    )
    comments = result.scalars().all()
    out = []
    for c in comments:
        u = await db.get(User, c.user_id)
        out.append(
            ForumCommentResponse(
                id=c.id,
                post_id=c.post_id,
                body=c.body,
                parent_id=c.parent_id,
                is_accepted=c.is_accepted,
                upvotes=c.upvotes,
                user_id=c.user_id,
                created_at=c.created_at,
                author_name=u.name if u else None,
            )
        )
    return out


@router.post("/posts/{post_id}/comments", response_model=ForumCommentResponse)
async def add_comment(
    post_id: uuid.UUID, body: ForumCommentCreate, user: CurrentUser, db: DbSession
):
    post = await db.get(ForumPost, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    comment = ForumComment(
        post_id=post_id,
        user_id=user.id,
        body=body.body,
        parent_id=body.parent_id,
    )
    db.add(comment)
    await db.flush()
    return ForumCommentResponse(
        id=comment.id,
        post_id=comment.post_id,
        body=comment.body,
        parent_id=comment.parent_id,
        is_accepted=False,
        upvotes=0,
        user_id=user.id,
        created_at=comment.created_at,
        author_name=user.name,
    )


@router.post("/posts/{post_id}/upvote")
async def upvote_post(post_id: uuid.UUID, user: CurrentUser, db: DbSession):
    post = await db.get(ForumPost, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Not found")
    existing = await db.execute(
        select(ForumVote).where(
            ForumVote.user_id == user.id,
            ForumVote.target_type == "post",
            ForumVote.target_id == post_id,
        )
    )
    if existing.scalar_one_or_none():
        return {"upvotes": post.upvotes}
    db.add(ForumVote(user_id=user.id, target_type="post", target_id=post_id))
    post.upvotes += 1
    return {"upvotes": post.upvotes}


@router.post("/comments/{comment_id}/accept")
async def accept_comment(comment_id: uuid.UUID, user: CurrentUser, db: DbSession):
    comment = await db.get(ForumComment, comment_id)
    if not comment:
        raise HTTPException(status_code=404, detail="Not found")
    post = await db.get(ForumPost, comment.post_id)
    if not post or post.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only post author can accept")
    result = await db.execute(select(ForumComment).where(ForumComment.post_id == post.id))
    for c in result.scalars().all():
        c.is_accepted = c.id == comment.id
    return {"ok": True}
