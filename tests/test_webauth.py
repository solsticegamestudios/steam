import vcr
import unittest
from unittest import mock
from urllib.parse import parse_qs
import requests

from steam import webauth as wa
from steam.enums import EResult
from steam.guard import SteamAuthenticator

class WACase(unittest.TestCase):
    @mock.patch('steam.webauth.make_requests_session')
    def test_http_error(self, mrs_mock):
        mm = mrs_mock.return_value = mock.MagicMock()

        mm.get.side_effect = requests.exceptions.ConnectTimeout('test')
        mm.post.side_effect = requests.exceptions.ConnectTimeout('test')

        with self.assertRaises(wa.HTTPError):
            wa.WebAuth('a', 'b').login()

        mm.post.reset_mock()
        mm.get.side_effect = requests.exceptions.ReadTimeout('test')
        mm.post.side_effect = requests.exceptions.ReadTimeout('test')

        with self.assertRaises(wa.HTTPError):
            wa.WebAuth('c', 'd').login()

    @vcr.use_cassette('vcr/webauth_user_pass_only_success.yaml', mode='none', serializer='yaml')
    def test_login_user_and_pass_only_ok(self):
        user = wa.WebAuth('testuser', 'testpass')
        s = user.login()

        self.assertTrue(user.logged_on)
        self.assertEqual(user.access_token, 'A'*16)
        self.assertEqual(user.refresh_token, 'B'*16)

        self.assertIsInstance(s, requests.Session)
        self.assertEqual(s, user.login())

    @vcr.use_cassette('vcr/webauth_user_pass_only_success.yaml', mode='none', serializer='yaml')
    @mock.patch('steam.webapi.post')
    def test_mobile_authenticator(self, post_mock):
        user = wa.MobileWebAuth('testuser', 'testpass')
        user.login()

        SteamAuthenticator(backend=user).status()

        self.assertEqual(post_mock.call_args[1]['params']['access_token'], 'A'*16)

    @mock.patch('requests.Session.send', side_effect=requests.exceptions.ConnectionError)
    def test_enums_sent_as_numbers(self, send_mock):
        for auth_class, platform_type in ((wa.WebAuth, '1'), (wa.MobileWebAuth, '3')):
            user = auth_class('testuser', 'testpass')

            with self.assertRaises(wa.HTTPError):
                user._startSessionWithCredentials('', 0)

            form = parse_qs(send_mock.call_args[0][0].body)
            self.assertEqual(form['platform_type'], [platform_type])
            self.assertEqual(form['persistence'], ['1'])

            with self.assertRaises(wa.HTTPError):
                user._update_login_token('ABCDE')

            form = parse_qs(send_mock.call_args[0][0].body)
            self.assertEqual(form['code_type'], ['3'])

    @mock.patch('requests.Session.send')
    def test_login_errors(self, send_mock):
        for eresult, error in (
            (EResult.InvalidPassword, wa.LoginIncorrect),
            (EResult.RateLimitExceeded, wa.TooManyLoginFailures),
            (EResult.AccountLoginDeniedThrottle, wa.TooManyLoginFailures),
            (EResult.ServiceUnavailable, wa.WebAuthException),
        ):
            resp = send_mock.return_value = requests.Response()
            resp.status_code = 200
            resp.headers['x-eresult'] = str(int(eresult))
            resp._content = b'{"response": {"interval": 5, "extended_error_message": ""}}'

            with self.assertRaises(wa.WebAuthException) as cm:
                wa.WebAuth('testuser', 'testpass')._startSessionWithCredentials('', 0)

            self.assertIs(type(cm.exception), error)
            self.assertIn(eresult.name, str(cm.exception))

    @vcr.use_cassette('vcr/webauth_user_pass_only_fail.yaml', mode='none', serializer='yaml')
    def test_login_user_and_pass_only_fail(self):
        with self.assertRaises(wa.LoginIncorrect):
            wa.WebAuth('testuser', 'testpass').login()
            wa.WebAuth('testuser').login('testpass')
