import unittest
from types import SimpleNamespace
from unittest import mock

from steam.client.cdn import CDNClient
from steam.enums import EResult
from steam.exceptions import ManifestError, SteamError
from steam.steamid import SteamID


class CDNClientTest(unittest.TestCase):
    def setUp(self):
        self.steam = mock.Mock(cell_id=0, steam_id=SteamID(1, type='AnonUser', universe='Public'))
        self.steam.get_product_info.return_value = {'packages': {17906: {'appids': {}, 'depotids': {'0': 1004}}}}

        with mock.patch.object(CDNClient, 'fetch_content_servers'):
            self.cdn = CDNClient(self.steam)

        self.cdn.get_manifest_request_code = mock.Mock(return_value=1)
        self.cdn.get_manifest = lambda app_id, depot_id, *args, **kwargs: SimpleNamespace(depot_id=depot_id)

    def test_free_to_download(self):
        def app_info(app_id, common):
            return {'apps': {app_id: {'common': common, 'depots': {
                'branches': {'public': {}},
                '1004': {'manifests': {'public': '1'}},
                '4021': {'manifests': {'public': '2'}},
            }}}}

        self.steam.get_product_info.side_effect = [app_info(1, {}), app_info(2, {'freetodownload': '1'})]

        self.assertEqual([m.depot_id for m in self.cdn.get_manifests(1)], [1004])
        self.assertEqual([m.depot_id for m in self.cdn.get_manifests(2)], [1004, 4021])

    def test_workshop_item_errors(self):
        self.steam.send_um_and_wait.return_value = None

        with self.assertRaises(SteamError) as cm:
            self.cdn.get_manifest_for_workshop_item(123)

        self.assertEqual(cm.exception.eresult, EResult.Timeout)

        details = SimpleNamespace(result=EResult.OK, hcontent_file=5, consumer_appid=4000)
        self.steam.send_um_and_wait.return_value = SimpleNamespace(
            header=SimpleNamespace(eresult=EResult.OK),
            body=SimpleNamespace(publishedfiledetails=[details]),
        )
        self.cdn.get_manifest_request_code.side_effect = SteamError('No access', EResult.AccessDenied)

        with self.assertRaises(ManifestError) as cm:
            self.cdn.get_manifest_for_workshop_item(123)

        self.assertEqual((cm.exception.app_id, cm.exception.depot_id, cm.exception.manifest_gid), (4000, 4000, 5))
        self.assertEqual(cm.exception.eresult, EResult.AccessDenied)
