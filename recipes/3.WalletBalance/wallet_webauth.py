import re
from steam.webauth import WebAuth

webauth = WebAuth()
session = webauth.cli_login(input("Steam user: "))

resp = session.get('https://store.steampowered.com/account/store_transactions/')
resp.raise_for_status()
balance = re.search(r'store_transactions/">(?P<balance>.*?)</a>', resp.text).group('balance')
print("Current balance: %s" % balance)
