"""
Web related features
"""
from steam.enums import EResult
from steam.utils.web import make_requests_session, generate_session_id


class Web:
    def get_web_session_cookies(self):
        """Get web authentication cookies

        .. note::
            Only works if you logged in with a ``refresh_token``. See :meth:`.SteamClient.login`

        :return: dict with authentication cookies
        :rtype: :class:`dict`, :class:`None`
        """
        if not self.logged_on: return None

        if not self._refresh_token:
            self._LOG.error("Can't get web cookies without logging in with a refresh_token")
            return None

        resp = self.send_um_and_wait('Authentication.GenerateAccessTokenForApp#1', {
            'refresh_token': self._refresh_token,
            'steamid': self.steam_id,
        })

        if resp is None or resp.header.eresult != EResult.OK:
            eresult = EResult.Timeout if resp is None else EResult(resp.header.eresult)
            self._LOG.error("Failed to get web cookies: %s", repr(eresult))
            return None

        return {
            'steamLoginSecure': f'{self.steam_id.as_64}||{resp.body.access_token}',
        }

    def get_web_session(self, language='english'):
        """Get a :class:`requests.Session` that is ready for use

        See :meth:`get_web_session_cookies`

        .. note::
            Auth cookies will only be send to ``(help|store).steampowered.com`` and ``steamcommunity.com`` domains

        .. note::
            Auth cookies expire after about a day. Call this again to get a new session

        :param language: localization language for steam pages
        :type language: :class:`str`
        :return: authenticated Session ready for use
        :rtype: :class:`requests.Session`, :class:`None`
        """
        cookies = self.get_web_session_cookies()
        if cookies is None:
            return None

        session = make_requests_session()
        session_id = generate_session_id()

        for domain in ['store.steampowered.com', 'help.steampowered.com', 'steamcommunity.com']:
            for name, val in cookies.items():
                secure = (name == 'steamLoginSecure')
                session.cookies.set(name, val, domain=domain, secure=secure)

            session.cookies.set('Steam_Language', language, domain=domain)
            session.cookies.set('birthtime', '-3333', domain=domain)
            session.cookies.set('sessionid', session_id, domain=domain)

        return session
