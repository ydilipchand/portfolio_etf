
from kiteconnect import KiteConnect
import sqlite3
from datetime import date
import json

file_name = "data.json"
with open(file_name, "r") as file:
    data = json.load(file)

#data = {
#    "api_key": "5ww7lmqvrvf93773",
#    "apisecret": "lcwypsnl89j863j50eohhfghpojbfah1",
#    "accesstoken": ""
#}

kite = KiteConnect(api_key=data["api_key"])

#temptoken = data["temptoken"]
#ttoken='dasdasdsafdfasfsafdfdfw34sa'
#data["accesstoken"] = kite.generate_session(ttoken, api_secret=data["apisecret"])["access_token"]
data["accesstoken"] = kite.generate_session(data["temptoken"], api_secret=data["apisecret"])["access_token"]
kite.set_access_token(data["accesstoken"])
print(data["accesstoken"])
print(data)

with open(file_name, "w") as file:
    json.dump(data, file, indent=4)

ltp = kite.ltp('NSE:NIFTY 50')
#ltp = ltp['NSE:INFY']['last_price']
print("NSE",ltp)

print("INFY",kite.ltp('NSE:INFY'))

