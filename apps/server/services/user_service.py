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
        db: AsyncSession,
        user_id: UUID,
        display_name: str | None = None,
        email: str | None = None,
        status: str | None = None,
        role: str | None = None,
    ) -> User:
        user = await UserService.get_user(db, user_id)
        if display_name is not None:
            user.display_name = display_name
        if email is not None:
            user.email = email
        if status is not None:
            user.status = status
        if role is not None:
            user.role = role
        await db.flush()
        await db.refresh(user)
        return user

    @staticmethod
    async def reset_password(db: AsyncSession, user_id: UUID, new_password_hash: str) -> User:
        """管理员重置用户密码（不需要旧密码）。"""
        user = await UserService.get_user(db, user_id)
        user.password_hash = new_password_hash
        await db.flush()
        return user

    @staticmethod
    async def delete_user(db: AsyncSession, user_id: UUID) -> None:
        user = await UserService.get_user(db, user_id)
        await db.delete(user)
        await db.flush()
