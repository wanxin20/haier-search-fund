"""User CRUD service."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import NotFoundError
from apps.server.models.user import User


class UserService:
    @staticmethod
    async def list_users(
        db: AsyncSession, offset: int = 0, limit: int = 50, role: str | None = None
    ) -> tuple[list[User], int]:
        q = select(User)
        count_q = select(func.count()).select_from(User)
        if role:
            q = q.where(User.role == role)
            count_q = count_q.where(User.role == role)
        total = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(q.offset(offset).limit(limit).order_by(User.created_at.desc()))
        return list(result.scalars().all()), total

    @staticmethod
    async def get_user(db: AsyncSession, user_id: UUID) -> User:
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise NotFoundError("User not found")
        return user

    @staticmethod
    async def update_user(
        db: AsyncSession, user_id: UUID, **kwargs: str | None
    ) -> User:
        user = await UserService.get_user(db, user_id)
        for key, value in kwargs.items():
            if value is not None and hasattr(user, key):
                setattr(user, key, value)
        await db.flush()
        return user

    @staticmethod
    async def delete_user(db: AsyncSession, user_id: UUID) -> None:
        user = await UserService.get_user(db, user_id)
        await db.delete(user)
        await db.flush()
