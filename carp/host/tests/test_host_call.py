import asyncio
import tempfile
from carp.channel import UnixSocketChannel
from carp.service import ApiFunction
from carp.host import Host
from carp.host.rpc_errors import (
    RemoteServiceError,
    CallTimeoutError,
    ConnectionClosedError,
)

from unittest import IsolatedAsyncioTestCase


class TestHostCall(IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.sockname = tempfile.mktemp()
        self.server_channel = UnixSocketChannel(socket_path=self.sockname)
        self.server_host = Host()
        self.client_channel = UnixSocketChannel(socket_path=self.sockname)
        self.client_host = Host()

        await self.server_host.start(self.server_channel)
        await self.client_host.connect(self.client_channel)

    async def asyncTearDown(self):
        await self.client_host.stop()
        await self.server_host.stop()
        await self.client_channel.close()
        await self.server_channel.close()

    async def test_call_locally(self):
        """
        A service that is local to the caller can be used
        """
        func_called = asyncio.Event()
        async def svc_func():
            func_called.set()
            return True

        await self.client_host.export(svc_func)
        clnt_svc = await self.client_host.require(svc_func)

        result = await clnt_svc()

        self.assertEqual(result, True)

    async def test_call_serv_to_client_remotely(self):
        """
        A service that is remote from the caller can be used
        """
        func_called = asyncio.Event()

        async def svc_func():
            func_called.set()
            return True

        await self.client_host.export(svc_func)
        server_svc = await self.server_host.require(svc_func)

        result = await server_svc()
        self.assertEqual(result, True)

    async def test_call_client_to_serv_remotely(self):
        """
        A service that is remote from the caller can be used
        """
        func_called = asyncio.Event()

        async def svc_func():
            func_called.set()
            return True

        await self.server_host.export(svc_func)
        client_svc = await self.client_host.require(svc_func)

        result = await client_svc()
        self.assertEqual(result, True)

    async def test_call_remotely__args(self):
        """
        A service with arguments works as expected
        """
        func_called = asyncio.Event()

        async def svc_func(arg1, arg2):
            func_called.set()
            return [arg1, arg2]

        await self.server_host.export(svc_func)
        client_svc = await self.client_host.require(svc_func)

        test_values = [
            [12, 34],
            ["hello", "world"],
            [[12, 34, 56], [78, 90]],
            [dict(a=1, b=2), dict(c=3, d=4)]
        ]

        for v in test_values:
            result = await client_svc(*v)
            self.assertEqual(result, v)

    async def test_call_remotely__exception(self):
        """
        Remote service raising an exception raises one locally
        """
        func_called = asyncio.Event()

        async def svc_func():
            func_called.set()
            raise ValueError

        await self.server_host.export(svc_func)
        client_svc = await self.client_host.require(svc_func)

        with self.assertRaises(RemoteServiceError) as ctx:
            await client_svc()
        self.assertEqual(ctx.exception.code, "remote_service_error")
        self.assertEqual(ctx.exception.message, "ValueError")

    async def test_call_timeout(self):
        """
        A call that never gets a response times out.
        """
        async def svc_func():
            # Never returns / never sends a response
            await asyncio.Event().wait()

        await self.server_host.export(svc_func)
        client_svc = await self.client_host.require(svc_func)

        with self.assertRaises(CallTimeoutError) as ctx:
            await client_svc(timeout=0.1)
        self.assertEqual(ctx.exception.code, "call_timeout")

    async def test_connection_closed_fails_pending_calls(self):
        """
        When a channel disconnects, in-flight calls fail fast
        instead of waiting forever.
        """
        async def svc_func():
            # Never responds
            await asyncio.Event().wait()

        await self.server_host.export(svc_func)
        client_svc = await self.client_host.require(svc_func)

        # Start a call that will hang
        call_task = asyncio.create_task(client_svc(timeout=None))

        # Let it get registered as pending
        await asyncio.sleep(0.1)

        # Close the server's connected channel to the client, which
        # causes the client's read to get EOF and detect the disconnect.
        server_to_client = self.server_host.hosts_remote.get(self.client_host.id)
        if server_to_client is not None:
            await server_to_client.close()

        # Give the disconnect handler time to run
        await asyncio.sleep(0.2)

        # The call should fail with ConnectionClosedError, not hang
        with self.assertRaises(ConnectionClosedError):
            await call_task
