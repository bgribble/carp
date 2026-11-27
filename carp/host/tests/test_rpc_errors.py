"""
test_rpc_errors.py -- tests for structured RPC error types that
cross an RPC boundary intact.
"""
from unittest import TestCase

from carp.host.rpc_errors import (
    RpcError,
    RemoteServiceError,
    CallTimeoutError,
    ConnectionClosedError,
    SerializationError,
    deserialize_rpc_error,
)


class TestRpcErrorBase(TestCase):
    def test_default_code(self):
        err = RpcError("something went wrong")
        self.assertEqual(err.message, "something went wrong")
        self.assertEqual(err.code, "rpc_error")
        self.assertIsNone(err.cause)
        # traceback is only meaningful when an exception is active
        self.assertIsInstance(err.traceback, str)

    def test_custom_code(self):
        err = RpcError("boom", code="custom_code")
        self.assertEqual(err.code, "custom_code")

    def test_to_dict_round_trip(self):
        orig = RemoteServiceError(
            "ValueError: bad input",
            code="remote_service_error",
            cause=ValueError("bad input"),
        )
        d = orig.to_dict()
        self.assertEqual(d["type"], "RemoteServiceError")
        self.assertEqual(d["code"], "remote_service_error")
        self.assertEqual(d["message"], "ValueError: bad input")
        self.assertEqual(d["cause"], "bad input")

        rebuilt = deserialize_rpc_error(d)
        self.assertIsInstance(rebuilt, RemoteServiceError)
        self.assertEqual(rebuilt.code, "remote_service_error")
        self.assertEqual(rebuilt.message, "ValueError: bad input")
        self.assertEqual(rebuilt.cause, "bad input")

    def test_deserialize_unknown_type_falls_back_to_base(self):
        d = {
            "type": "NonExistentError",
            "code": "weird_code",
            "message": "some error",
        }
        err = deserialize_rpc_error(d)
        self.assertIsInstance(err, RpcError)
        self.assertNotIsInstance(err, RemoteServiceError)
        self.assertEqual(err.code, "weird_code")
        self.assertEqual(err.message, "some error")

    def test_subclass_codes(self):
        self.assertEqual(RemoteServiceError.code, "remote_service_error")
        self.assertEqual(CallTimeoutError.code, "call_timeout")
        self.assertEqual(ConnectionClosedError.code, "connection_closed")
        self.assertEqual(SerializationError.code, "serialization_error")

    def test_repr(self):
        err = RemoteServiceError("thing broke", code="rs_error")
        self.assertIn("rs_error", repr(err))
        self.assertIn("thing broke", repr(err))


class TestRpcErrorAsException(TestCase):
    def test_can_be_raised_and_caught(self):
        with self.assertRaises(RemoteServiceError) as ctx:
            raise RemoteServiceError("remote failure")
        self.assertEqual(str(ctx.exception), "remote failure")

    def test_caught_as_base(self):
        with self.assertRaises(RpcError):
            try:
                raise ConnectionClosedError("gone")
            except RpcError:
                raise
