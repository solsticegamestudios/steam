wallet_steamclient.py
---------------------

Prompts for login, handles code prompts and prints wallet balance.
Since there is no handling for the result of ``login()`` there
might be situations where it breaks, like when Steam is down.

wallet_webauth.py
-----------------

This script logs into the Steam website instead.
Once logged in, it requests a single page and finds the balance in the source code.
The script breaks if the account doesn't have a wallet, or if Steam changes the page.
