"""User CRUD service."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import AppError, ConflictError, NotFoundError
from apps.server.models.user import User
from apps.server.models.enums import UserRole
from apps.server.utils.search import keyword_ilike_clause


class UserService:
    @staticmethod
    async def list_users(
        db: AsyncSession,
        offset: int = 0,
        limit: int = 50,
        role: str | None = None,
        keyword: str | None = None,
    ) -> tuple[list[User], int]:
        q = select(User)
        count_q = select(func.count()).select_from(User)
        if role:
            q = q.where(User.role == role)
            count_q = count_q.where(User.role == role)
        kw_clause = keyword_ilike_clause(
            keyword, User.username, User.email, User.display_name
        )
        if kw_clause is not None:
            q = q.where(kw_clause)
            count_q = count_q.where(kw_clause)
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
        if email is not None and email != user.email:
            # B4: 校验 email 唯一性
            existing = await db.execute(
                select(User).where(User.email == email, User.id != user_id)
            )
            if existing.scalar_one_or_none():
                raise ConflictError(message="该邮箱已被其他用户使用")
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
        # B3: 禁止删除最后一个 SUPER_ADMIN
        if user.role == UserRole.SUPER_ADMIN:
            count = (await db.execute(
                select(func.count()).select_from(User).where(User.role == UserRole.SUPER_ADMIN)
            )).scalar() or 0
            if count <= 1:
                raise AppError(
                    code="LAST_SUPER_ADMIN",
                    message="不能删除系统中唯一的超级管理员",
                    status_code=400,
                )
        await db.delete(user)
        await db.flush()
