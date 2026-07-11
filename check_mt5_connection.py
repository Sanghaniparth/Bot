# """Safely verify that this Windows user's MT5 terminal accepts its demo login.

# Keep ``pass.txt`` out of source control.  It must contain labelled lines, for
# example::

#     login: 12345678
#     password: your-trading-password

# An ``investor: ...`` line is deliberately ignored: investor credentials are
# read-only and cannot run this bot.
# """
# from pathlib import Path
# import re
# import sys

# import MetaTrader5 as mt5


# TERMINAL_PATH = r"C:\Program Files\MetaTrader 5\terminal64.exe"


# def value(text: str, names: str) -> str | None:
#     return (re.search(
#         rf"(?im)^\s*(?:{names})\s*[:=]?\s*(\S+)\s*$", text
#     ) or [None, None])[1]


# def main() -> int:
#     secret_file = Path("pass.txt")
#     if not secret_file.is_file():
#         print("pass.txt was not found.")
#         return 2

#     text = secret_file.read_text(encoding="utf-8")
#     login_text = value(text, r"login|id")
#     password = value(text, r"password|pass")
#     if not login_text or not login_text.isdigit() or not password:
#         print("pass.txt needs labelled 'login:' and 'password:' lines. "
#               "Do not use the investor password.")
#         return 2

#     ok = mt5.initialize(
#         TERMINAL_PATH,
#         login=int(login_text),
#         password=password,
#         server="MetaQuotes-Demo",
#         timeout=60_000,
#     )
#     print(login_text, password)
#     print(f"Connected: {ok}")
#     print(f"MT5 result: {mt5.last_error()}")
#     if ok:
#         account = mt5.account_info()
#         print("Account:", {
#             "login": account.login,
#             "server": account.server,
#             "trade_allowed": account.trade_allowed,
#         })
#     mt5.shutdown()
#     return 0 if ok else 1


# if __name__ == "__main__":
#     sys.exit(main())


# import MetaTrader5 as mt5

# PATH = r"C:\Program Files\MetaTrader 5\terminal64.exe"

# print(mt5.initialize(
#     path=PATH,
#     login=5052901755,
#     password="Sf-tY2Zf",
#     server="MetaQuotes-Demo"
# ))

# print(mt5.last_error())

# print(mt5.account_info())

# mt5.shutdown()