import vcr
import unittest
from unittest import mock
from urllib.parse import parse_qs
import requests

from steam import webauth as wa
from steam.enums import EResult
from steam.enums.proto import EAuthSessionGuardType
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

    @mock.patch('steam.webauth.WebAuth._encrypt_password', return_value=('', 0))
    @mock.patch('steam.webauth.WebAuth.send_api_request')
    def test_login_codes(self, api_mock, _):
        def steam(data, interface, method, version):
            if method == 'BeginAuthSessionViaCredentials':
                logins.append(data['account_name'])
                accepted.clear()
                return {'response': {'client_id': '1', 'request_id': 'A', 'steamid': '76561197960287930',
                                     'allowed_confirmations': [{'confirmation_type': int(guard_type)}]}}
            if method == 'UpdateAuthSessionWithSteamGuardCode':
                # Every login has its own code
                accepted.append(data['code'] == 'CODE%d' % len(logins) and data['code_type'] == guard_type)
            if method == 'PollAuthSessionStatus' and any(accepted):
                return {'response': {'refresh_token': 'B'*16, 'access_token': 'A'*16}}
            return {'response': {}}

        api_mock.side_effect = steam

        # A code from an email has to finish the login that sent it
        logins, accepted, guard_type = [], [], EAuthSessionGuardType.EmailCode
        user = wa.WebAuth()

        with self.assertRaises(wa.TwoFactorCodeRequired):
            user.login('testuser', 'testpass')
        with self.assertRaises(wa.TwoFactorCodeRequired):
            user.login(code='WRONG')

        user.login(code='CODE1')
        self.assertTrue(user.logged_on)
        self.assertEqual(logins, ['testuser'])

        # A different account needs a login of its own
        logins, accepted = [], []
        user = wa.WebAuth()

        with self.assertRaises(wa.TwoFactorCodeRequired):
            user.login('testuser', 'testpass')
        with self.assertRaises(wa.TwoFactorCodeRequired):
            user.login('otheruser', 'testpass', code='CODE1')

        user.login(code='CODE2')
        self.assertEqual(logins, ['testuser', 'otheruser'])

        logins, accepted = [], []
        user = wa.WebAuth('testuser', 'testpass')

        self.assertIs(user.login(email_required=True)('CODE1'), user.session)
        self.assertTrue(user.logged_on)

        # A code from the Steam app can go in right away
        logins, accepted, guard_type = [], [], EAuthSessionGuardType.DeviceCode
        user = wa.WebAuth('testuser', 'testpass')

        user.login(code='CODE1')
        self.assertTrue(user.logged_on)

    @mock.patch('steam.webauth.getpass', side_effect=KeyboardInterrupt)
    def test_cli_login_prompt(self, getpass_mock):
        for user, username in ((wa.WebAuth('testuser'), ''), (wa.WebAuth(), 'testuser')):
            with self.assertRaises(KeyboardInterrupt):
                user.cli_login(username)

            getpass_mock.assert_called_with("Enter password for 'testuser': ")

    @vcr.use_cassette('vcr/webauth_user_pass_only_fail.yaml', mode='none', serializer='yaml')
    def test_login_user_and_pass_only_fail(self):
        with self.assertRaises(wa.LoginIncorrect):
            wa.WebAuth('testuser', 'testpass').login()
            wa.WebAuth('testuser').login('testpass')
