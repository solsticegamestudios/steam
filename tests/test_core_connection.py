import unittest
from unittest.mock import Mock

import gevent
from gevent import ssl
from gevent.server import StreamServer
from wsproto import WSConnection, events as wsevents
from wsproto.connection import ConnectionType

from steam.core.connection import WebsocketConnection

class WebsocketConnection_Scenarios(unittest.TestCase):
    def setUp(self):
        timeout = gevent.Timeout.start_new(20)
        self.addCleanup(timeout.close)

        # gevent on Windows misses clients if a new server reuses the old one's socket number right away
        self.addCleanup(gevent.sleep, 0.01)

        self.answer = wsevents.AcceptConnection()
        self.server = StreamServer(('127.0.0.1', 0), self.serve)
        self.server.start()
        self.addCleanup(self.server.stop)

        self.conn = WebsocketConnection()
        self.addCleanup(self.conn.disconnect)

        # The test server doesn't use TLS
        self.conn.ssl_ctx = Mock()
        self.conn.ssl_ctx.wrap_socket.side_effect = lambda sock, server_hostname: sock

    def serve(self, sock, address):
        ws = WSConnection(ConnectionType.SERVER)

        while self.answer:
            data = sock.recv(4096)

            if not data:
                return

            ws.receive_data(data)

            for event in ws.events():
                if isinstance(event, wsevents.Request):
                    sock.sendall(ws.send(self.answer))

                    if isinstance(self.answer, wsevents.RejectConnection):
                        return
                elif isinstance(event, wsevents.BytesMessage):
                    if event.data == b'ping me':
                        sock.sendall(ws.send(wsevents.Ping(payload=b'hi')))
                    else:
                        sock.sendall(ws.send(wsevents.BytesMessage(data=event.data)))
                elif isinstance(event, wsevents.Pong):
                    sock.sendall(ws.send(wsevents.BytesMessage(data=b'got pong ' + event.payload)))
                elif isinstance(event, wsevents.CloseConnection):
                    sock.sendall(ws.send(event.response()))
                    return

    def connect(self):
        return self.conn.connect(('127.0.0.1', self.server.server_port))

    def test_ssl_context_is_gevents(self):
        # Connecting freezes the whole program if the SSLContext isn't gevent's
        self.assertIsInstance(WebsocketConnection().ssl_ctx, ssl.SSLContext)

    def test_messages(self):
        self.assertTrue(self.connect())

        self.conn.put_message(b'hello')
        self.assertEqual(next(iter(self.conn)), b'hello')

    def test_reconnect(self):
        self.assertTrue(self.connect())
        self.conn.disconnect()
        self.assertRaises(StopIteration, next, iter(self.conn))

        self.assertTrue(self.connect())
        self.conn.put_message(b'hello again')
        self.assertEqual(next(iter(self.conn)), b'hello again')

    def test_ping(self):
        self.assertTrue(self.connect())

        self.conn.put_message(b'ping me')
        self.assertEqual(next(iter(self.conn)), b'got pong hi')

    def test_connect_rejected(self):
        self.answer = wsevents.RejectConnection(status_code=503)
        self.assertFalse(self.connect())

        # The next server can still work
        self.answer = wsevents.AcceptConnection()
        self.assertTrue(self.connect())

    def test_connect_closed_by_server(self):
        self.answer = None
        self.assertFalse(self.connect())

    def test_connect_refused(self):
        self.server.stop()
        self.assertFalse(self.connect())
