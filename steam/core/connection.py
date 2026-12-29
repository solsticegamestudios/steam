import struct
import logging

import gevent
from gevent import socket
from gevent import ssl
from gevent import queue
from gevent import event
from gevent.select import select as gselect

import certifi

from wsproto import WSConnection, events as wsevents
from wsproto.connection import ConnectionType, ConnectionState

logger = logging.getLogger("Connection")


class Connection:

    def __init__(self):
        self.socket = None
        self.connected = False
        self.server_addr = None

        self._reader = None
        self._writer = None
        self._readbuf = b''
        self.send_queue = queue.Queue()
        self.recv_queue = queue.Queue()

        self.event_connected = event.Event()

    @property
    def local_address(self):
        return self.socket.getsockname()[0]

    def connect(self, server_addr):
        self._new_socket()

        logger.debug("Attempting connection to %s", str(server_addr))

        try:
            self._connect(server_addr)
        except OSError:
            return False

        self.server_addr = server_addr
        self.recv_queue.queue.clear()

        self._reader = gevent.spawn(self._reader_loop)
        self._writer = gevent.spawn(self._writer_loop)

        # how this gets set is implementation dependent
        gevent.wait([self.event_connected, self._reader], timeout=10, count=1)

        if not self.event_connected.is_set():
            self._cleanup()
            return False

        return True

    def disconnect(self):
        if not self.event_connected.is_set():
            return
        self.event_connected.clear()

        self._cleanup()

        logger.debug("Disconnected.")

    def _cleanup(self):
        self.server_addr = None

        if self._reader:
            self._reader.kill(block=False)
            self._reader = None
        if self._writer:
            self._writer.kill(block=False)
            self._writer = None

        self._readbuf = b''
        self.send_queue.queue.clear()
        self.recv_queue.queue.clear()
        self.recv_queue.put(StopIteration)

        self.socket.close()

    def __iter__(self):
        return self.recv_queue

    def put_message(self, message):
        self.send_queue.put(message)
    
    def _new_socket(self):
        raise TypeError("{}: _new_socket is unimplemented".format(self.__class__.__name__))

    def _connect(self, server_addr):
        raise TypeError("{}: _connect is unimplemented".format(self.__class__.__name__))
    
    def _reader_loop(self):
        raise TypeError("{}: _reader_loop is unimplemented".format(self.__class__.__name__))

    def _writer_loop(self):
        raise TypeError("{}: _writer_loop is unimplemented".format(self.__class__.__name__))

class TCPConnection(Connection):

    MAGIC = b'VT01'
    FMT = '<I4s'
    FMT_SIZE = struct.calcsize(FMT)

    def _new_socket(self):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    def _connect(self, server_addr):
        self.socket.connect(server_addr)
        logger.debug("Connected.")
        self.event_connected.set()

    def _read_data(self):
        try:
            return self.socket.recv(16384)
        except OSError:
            return ''

    def _write_data(self, data):
        self.socket.sendall(data)

    def _writer_loop(self):
        while True:
            message = self.send_queue.get()
            packet = struct.pack(TCPConnection.FMT, len(message), TCPConnection.MAGIC) + message
            try:
                self._write_data(packet)
            except:
                logger.debug("Connection error (writer).")
                self.disconnect()
                return

    def _reader_loop(self):
        while True:
            rlist, _, _ = gselect([self.socket], [], [])

            if self.socket in rlist:
                data = self._read_data()

                if not data:
                    logger.debug("Connection error (reader).")
                    self.disconnect()
                    return

                self._readbuf += data
                self._read_packets()

    def _read_packets(self):
        header_size = TCPConnection.FMT_SIZE
        buf = self._readbuf

        while len(buf) > header_size:
            message_length, magic = struct.unpack_from(TCPConnection.FMT, buf)

            if magic != TCPConnection.MAGIC:
                logger.debug("invalid magic, got %s" % repr(magic))
                self.disconnect()
                return

            packet_length = header_size + message_length

            if len(buf) < packet_length:
                return

            message = buf[header_size:packet_length]
            buf = buf[packet_length:]

            self.recv_queue.put(message)

        self._readbuf = buf

class WebsocketConnection(Connection):

    def __init__(self):
        super(WebsocketConnection, self).__init__()
        # Don't use create_default_context, otherwise connecting freezes the whole program
        self.ssl_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.ssl_ctx.load_verify_locations(certifi.where())
        self.event_wsdisconnected = event.Event()
        self._readbuf = b''

    def _new_socket(self):
        # WSConnection can't be reused after it closes
        self.ws = WSConnection(ConnectionType.CLIENT)
        self.event_wsdisconnected.clear()

    def _connect(self, server_addr):
        # tcp socket
        raw_socket = socket.create_connection(server_addr, timeout=5)
        self.socket = self.ssl_ctx.wrap_socket(raw_socket, server_hostname=server_addr[0])
        # websocket
        ws_host = ':'.join(map(str,server_addr))
        ws_send = self.ws.send(wsevents.Request(host=ws_host, target="/cmsocket/"))
        self.socket.sendall(ws_send)
        self.socket.settimeout(None)

    def put_message(self, message):
        logger.debug("sending message of length {}".format(len(message)))
        self.send_queue.put(wsevents.Message(data=message))

    def _writer_loop(self):
        while True:
            event = self.send_queue.get()
            try:
                self.socket.sendall(self.ws.send(event))
            except:
                logger.debug("Connection error (writer).")
                self.disconnect()
                return

    def _reader_loop(self):
        while True:
            rlist, _, _ = gselect([self.socket], [], [])

            if self.socket in rlist:

                try:
                    data = self.socket.recv(16384)
                except OSError:
                    data = ''

                if not data:
                    logger.debug("Connection error (reader).")
                    # Make sure disconnect() doesn't wait for a closing response, the server's already gone
                    self.event_wsdisconnected.set()
                    self.disconnect()
                    return
                
                logger.debug("Received {} bytes".format(len(data)))
                self.ws.receive_data(data)
                self._handle_events()
    
    def _handle_events(self):
        for event in self.ws.events():
            if isinstance(event, wsevents.AcceptConnection):
                logger.debug("WebSocket negotiation complete. Connected.")
                self.event_connected.set()
            elif isinstance(event, wsevents.RejectConnection):
                logger.debug("WebSocket connection was rejected. That's probably not good.")
            elif isinstance(event, wsevents.RejectData):
                logger.debug("Received rejection data: {}".format(repr(event.data)))
            elif isinstance(event, wsevents.TextMessage):
               logger.debug("Received websocket text message of length: {}".format(len(event.data)))
            elif isinstance(event, wsevents.BytesMessage):
                logger.debug("Received websocket bytes message of length: {}".format(len(event.data)))
                self._readbuf += event.data
                if event.message_finished:
                    self.recv_queue.put(self._readbuf)
                    self._readbuf = b''
                    
            elif isinstance(event, wsevents.Ping):
                logger.debug("Received ping: {}".format(repr(event.payload)))
                self.send_queue.put(event.response())
            elif isinstance(event, wsevents.Pong):
                logger.debug("Received pong: {}".format(repr(event.payload)))
            elif isinstance(event, wsevents.CloseConnection):
                logger.debug('Connection closed: code={} reason={}'.format(
                    event.code, event.reason
                ))
                if self.ws.state == ConnectionState.REMOTE_CLOSING:
                    self.send_queue.put(event.response())
                self.event_wsdisconnected.set()
            else:
                raise TypeError("Do not know how to handle event: {}".format((event)))

    def disconnect(self):
        # WebSocket closing handshake
        if self.event_connected.is_set() and not self.event_wsdisconnected.is_set():
            logger.debug("Disconnect called. Sending CloseConnection message.")
            self.send_queue.put(wsevents.CloseConnection(code=1000))
            # wait for notification from _reader_loop that the closing response was received
            self.event_wsdisconnected.wait(timeout=5)

        super(WebsocketConnection, self).disconnect()

class UDPConnection(Connection):
    def _new_socket(self):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
