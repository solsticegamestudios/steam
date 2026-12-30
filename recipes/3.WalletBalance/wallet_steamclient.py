from steam.client import SteamClient, EMsg
from steam.enums import ECurrencyCode
from steam.webauth import WebAuth

webauth = WebAuth()
webauth.cli_login(input("Steam user: "))
client = SteamClient()

@client.on(EMsg.ClientWalletInfoUpdate)
def print_balance(msg):
    bucks, cents = divmod(msg.body.balance64, 100)
    print("Current balance is {:d}.{:02d} {:s}".format(bucks,
                                                       cents,
                                                       ECurrencyCode(msg.body.currency).name
                                                       ))

client.login(webauth.username, access_token=webauth.refresh_token)
client.disconnect()
