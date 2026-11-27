import asyncio
import json
from carp.serializer import Serializable, ProtobufSerializer
from carp.serializer.protobuf import call_data_pb2


def _is_rpc_error(value) -> bool:
    """Duck-type check for RpcError without importing carp.host.rpc_errors.

    Importing that module at the top level creates a circular import:
    carp.service.call_data → carp.host.rpc_errors → carp.host.__init__
    → carp.host.host → carp.service (this module).
    """
    return (
        isinstance(value, Exception)
        and hasattr(value, "to_dict")
        and hasattr(value, "code")
    )


class CallData(Serializable):
    """
    CallData is the generic wrapper for a remote method or function
    call. It packages up the args and the identity of the called
    object and provides an asyncio.Event() which will be notified when
    the remote call is complete.
    """
    serializer = ProtobufSerializer
    protobuf_type = call_data_pb2.CallData
    call_counter = 0

    def __init__(self, *, call_id=None, instance_id=None, service_name, host_id, args, kwargs):
        if call_id is None:
            self.call_id = CallData.call_counter
            CallData.call_counter += 1
        else:
            self.call_id = call_id

        self.service_name = service_name
        self.host_id = host_id
        self.instance_id = instance_id
        self.args = args or []
        self.kwargs = kwargs or {}
        self.event = asyncio.Event()
        self.response = None


class CallResponse(Serializable):
    """
    CallResponse is what you get back when the call is complete
    """
    serializer = ProtobufSerializer
    protobuf_type = call_data_pb2.CallResponse

    def __init__(
        self,
        *,
        call_id,
        service_name,
        host_id,
        value,
        exception=None,
        error=None,
    ):
        self.call_id = call_id
        self.service_name = service_name
        self.host_id = host_id
        self.value = value
        self.exception = exception

        # If error arrived as a JSON string (e.g. from protobuf
        # deserialization), rebuild the structured RpcError.  An empty
        # string means "no error" (protobuf default for string fields).
        #
        # Imports are lazy here to avoid a circular import:
        # carp.service.call_data → carp.host.rpc_errors → carp.host.__init__
        # → carp.host.host → carp.service (this module).
        if isinstance(error, str):
            if error:
                try:
                    d = json.loads(error)
                    from carp.host.rpc_errors import deserialize_rpc_error
                    self.error = deserialize_rpc_error(d)
                except (ValueError, KeyError):
                    from carp.host.rpc_errors import RemoteServiceError
                    self.error = RemoteServiceError(error)
            else:
                self.error = None
        elif _is_rpc_error(error):
            self.error = error
        else:
            self.error = error

    def to_dict(self):
        return dict(
            call_id=self.call_id,
            service_name=self.service_name,
            host_id=self.host_id,
            value=self.value,
            exception=self.exception,
            error=self.error.to_dict() if _is_rpc_error(self.error) else self.error,
        )
