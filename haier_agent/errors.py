"""Unified exception hierarchy for the Haier Agent."""


class AgentError(Exception):
    """Base exception for all agent errors."""

    def __init__(self, message: str, code: str = "AGENT_ERROR"):
        self.message = message
        self.code = code
        super().__init__(message)


class SkillExecutionError(AgentError):
    """Raised when a skill fails during execution."""

    def __init__(self, skill_name: str, detail: str):
        super().__init__(
            f"技能 {skill_name} 执行失败: {detail}", code="SKILL_ERROR"
        )
        self.skill_name = skill_name
        self.detail = detail


class SessionNotFoundError(AgentError):
    """Raised when a requested session does not exist."""

    def __init__(self, session_id: str):
        super().__init__(
            f"会话 {session_id} 不存在", code="SESSION_NOT_FOUND"
        )
        self.session_id = session_id


class MemoryError(AgentError):
    """Raised on memory read/write failures."""

    def __init__(self, detail: str):
        super().__init__(detail, code="MEMORY_ERROR")


class SyncError(AgentError):
    """Raised on cloud sync failures."""

    def __init__(self, detail: str):
        super().__init__(detail, code="SYNC_ERROR")


class EmbeddingError(AgentError):
    """Raised when an embedding operation fails."""

    def __init__(self, detail: str):
        super().__init__(detail, code="EMBEDDING_ERROR")


class RAGError(AgentError):
    """Raised on RAG pipeline failures."""

    def __init__(self, detail: str):
        super().__init__(detail, code="RAG_ERROR")
