import random

from unittest import TestCase

from carp.serializer import Serializable, Serializer, ProtobufSerializer
from carp.serializer.protobuf.compiled_python.pytypes_pb2 import (
    PythonValueContainer,
    PythonArrayContainer,
    PythonDictContainer
)
from carp.service.call_data import CallResponse
from carp.host.rpc_errors import RemoteServiceError, ConnectionClosedError


class PValue(Serializable):
    serializer = ProtobufSerializer
    protobuf_type = PythonValueContainer

    def __init__(self, value):
        self.value = value


class PArray(Serializable):
    serializer = ProtobufSerializer
    protobuf_type = PythonArrayContainer

    def __init__(self, value):
        self.value = value


class PDict(Serializable):
    serializer = ProtobufSerializer
    protobuf_type = PythonDictContainer

    def __init__(self, value):
        self.value = value


class TestProtobufSerializer(TestCase):
    def test_pyvalue_types(self):
        """
        PythonValue protobuf message works as expected
        """
        values = [
            (123.4,),
            (12,),
            ("hello, world!",),
            (dict(a=1, b=2, c="hello", d=False),),
            ((1,2,3), [1,2,3]),
            (True,),
            (False,),
            (None,),
        ]

        for v in values:
            val = PValue(v[0])
            expected = v[1] if len(v) > 1 else v[0]

            serialized = val.serialize()

            deserialized = Serializer.deserialize(serialized)
            self.assertEqual(expected, deserialized.value)
            self.assertEqual(type(expected), type(deserialized.value))

    def test_python_array(self):
        """
        PythonArray protobuf message works as expected
        """
        val = [
            random.randint(1,1000000) for _ in range(100)
        ]
        pv = PArray(val)

        serialized = pv.serialize()

        deserialized = Serializer.deserialize(serialized)
        self.assertEqual(val, deserialized.value)


    def test_python_dict(self):
        """
        PythonArray protobuf message works as expected
        """
        val = {
            "a": 1,
            "b": 2,
            "c": True,
            "d": None
        }

        pv = PDict(val)

        serialized = pv.serialize()
        deserialized = Serializer.deserialize(serialized)
        self.assertIsInstance(deserialized, PDict)
        self.assertIsInstance(deserialized.value, dict)
        self.assertEqual(val, deserialized.value)


class TestCallResponseErrorRoundTrip(TestCase):
    def test_callresponse_with_rpc_error_round_trips(self):
        """
        A CallResponse carrying a RemoteServiceError serializes and
        deserializes back into a structured RpcError.
        """
        resp = CallResponse(
            call_id=42,
            service_name="my.service",
            host_id="host-1",
            value=None,
            exception="ValueError",
            error=RemoteServiceError(
                "ValueError: bad input",
                code="remote_service_error",
                cause=ValueError("bad input"),
            ),
        )

        serialized = resp.serialize()
        deserialized = Serializer.deserialize(serialized)

        self.assertIsInstance(deserialized, CallResponse)
        self.assertEqual(deserialized.call_id, 42)
        self.assertEqual(deserialized.service_name, "my.service")
        self.assertEqual(deserialized.host_id, "host-1")
        self.assertIsNone(deserialized.value)
        self.assertEqual(deserialized.exception, "ValueError")

        self.assertIsInstance(deserialized.error, RemoteServiceError)
        self.assertEqual(deserialized.error.code, "remote_service_error")
        self.assertEqual(deserialized.error.message, "ValueError: bad input")
        self.assertEqual(deserialized.error.cause, "bad input")

    def test_callresponse_with_connection_closed_error(self):
        """
        ConnectionClosedError (e.g. from a dropped transport) also
        round-trips through the wire.
        """
        resp = CallResponse(
            call_id=7,
            service_name="svc",
            host_id="host-2",
            value=None,
            exception=ConnectionClosedError.__name__,
            error=ConnectionClosedError(
                "Channel closed before response"
            ),
        )

        serialized = resp.serialize()
        deserialized = Serializer.deserialize(serialized)

        self.assertIsInstance(deserialized.error, ConnectionClosedError)
        self.assertEqual(deserialized.error.code, "connection_closed")
        self.assertEqual(
            deserialized.error.message, "Channel closed before response"
        )

    def test_callresponse_without_error(self):
        """
        A successful CallResponse (no error) still works.
        """
        resp = CallResponse(
            call_id=1,
            service_name="svc",
            host_id="host-1",
            value=42,
        )

        serialized = resp.serialize()
        deserialized = Serializer.deserialize(serialized)

        self.assertIsNone(deserialized.error)
        self.assertEqual(deserialized.value, 42)
