"""
模拟用户身份注入。

企业级 RAG 一定要有"基于用户权限过滤检索"。
真实环境通常通过 OIDC / JWT / 网关注入用户信息。
demo 里我们简化成请求头：
    X-User-Id:               用户名
    X-User-Department:       部门 (e.g. hr / finance / engineering / public)
    X-User-Permission-Level: 权限等级，整数，越大权限越高

下游检索器会用这三个字段过滤 Qdrant 的命中结果。
"""
from dataclasses import dataclass
from fastapi import Header


@dataclass
class UserContext:
    user_id: str
    department: str
    permission_level: int


def get_current_user(
    x_user_id: str = Header(default="anonymous"),
    x_user_department: str = Header(default="public"),
    x_user_permission_level: int = Header(default=1),
) -> UserContext:
    return UserContext(
        user_id=x_user_id,
        department=x_user_department,
        permission_level=int(x_user_permission_level),
    )
