"""应用级异常：与 HTTP 无关，由 api/errors.py 统一映射成响应。"""


class AppError(Exception):
    """可预期的业务错误，消息可以安全地返回给调用方。"""


class NotFoundError(AppError):
    """资源不存在或当前用户无权访问（统一返回 404，避免泄露存在性）。"""


class ConfigurationError(AppError):
    """缺少必要配置（例如模型密钥），通常映射为 503。"""


class AuthenticationError(AppError):
    """身份校验失败，通常映射为 401。"""
