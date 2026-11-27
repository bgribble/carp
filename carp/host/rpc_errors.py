"""
rpc_errors.py -- exceptions that can cross an RPC boundary intact.

These exceptions carry a stable error code, a human-readable message,
an optional cause, and an optional traceback so that a failure raised
in a remote service can be reconstructed faithfully on the calling
host.
"""

import traceback
from typing import Optional, Dict, Any


class RpcError(Exception):
    """Base class for errors that can be serialized across an RPC call."""

    code = "rpc_error"

    def __init__(
        self,
        message: str,
        *,
        code: Optional[str] = None,
        cause: Optional[BaseException] = None,
        tb: Optional[str] = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code or self.code
        self.cause = str(cause) if cause else None
        self.traceback = tb or traceback.format_exc()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.__class__.__name__,
            "code": self.code,
            "message": self.message,
            "cause": self.cause,
            "traceback": self.traceback,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "RpcError":
        inst = cls(d["message"], code=d.get("code"), cause=d.get("cause"))
        inst.traceback = d.get("traceback", "")
        return inst

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(code={self.code!r}, message={self.message!r})"


class RemoteServiceError(RpcError):
    """The remote service raised an exception."""

    code = "remote_service_error"


class CallTimeoutError(RpcError):
    """The call timed out waiting for a response."""

    code = "call_timeout"


class ConnectionClosedError(RpcError):
    """The transport channel closed before the call completed."""

    code = "connection_closed"


class SerializationError(RpcError):
    """Unable to serialize or deserialize a message."""

    code = "serialization_error"


# Registry so we can rebuild the correct subclass from the wire.
_RPC_ERROR_REGISTRY = {
    cls.__name__: cls
    for cls in (
        RpcError,
        RemoteServiceError,
        CallTimeoutError,
        ConnectionClosedError,
        SerializationError,
    )
}


def deserialize_rpc_error(d: Dict[str, Any]) -> RpcError:
    """Rebuild an :class:`RpcError` from a dictionary produced by
    :meth:`RpcError.to_dict`."""
    cls = _RPC_ERROR_REGISTRY.get(d.get("type"), RpcError)
    return cls.from_dict(d)
