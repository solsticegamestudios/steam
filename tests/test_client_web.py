import unittest
from unittest import mock

from steam.client import SteamClient
from steam.enums import EResult
from steam.steamid import SteamID


class TCWeb(unittest.TestCase):
    def setUp(self):
        self.client = SteamClient()
        self.client.logged_on = True
        self.client.steam_id = SteamID(76561197960287930)
        self.client._refresh_token = 'R'*16

        self.client.send_job = mock.Mock()
        self.client.wait_msg = mock.Mock()
        self.client.wait_msg.return_value.header.eresult = EResult.OK
        self.client.wait_msg.return_value.body.access_token = 'A'*16

    def assert_fails_with(self, error):
        with self.assertLogs('SteamClient', 'ERROR') as logs:
            self.assertIsNone(self.client.get_web_session())

        self.assertIn(error, logs.output[0])

    def test_get_web_session(self):
        session = self.client.get_web_session()

        message = self.client.send_job.call_args[0][0]
        self.assertEqual(message.header.target_job_name, 'Authentication.GenerateAccessTokenForApp#1')
        self.assertEqual(message.body.refresh_token, 'R'*16)
        self.assertEqual(message.body.steamid, 76561197960287930)

        for domain in ('store.steampowered.com', 'help.steampowered.com', 'steamcommunity.com'):
            self.assertEqual(session.cookies.get('steamLoginSecure', domain=domain), '76561197960287930||' + 'A'*16)

    def test_get_web_session_errors(self):
        self.client.wait_msg.return_value.header.eresult = EResult.AccessDenied
        self.assert_fails_with('AccessDenied')

        self.client.wait_msg.return_value = None
        self.assert_fails_with('Timeout')

        self.client._refresh_token = ''
        self.assert_fails_with('refresh_token')
