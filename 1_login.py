#!/usr/bin/env python
# coding: utf-8

# # Login - Manual Process 
# You need to Login once everyday.  After that you can keep using Access Token for whole day. Generate Access token post 7:30 AM.
# If you are going to use the API occasionally this approch will suffice. For extensive usage see video on Automatic Login

# In[9]:


from kiteconnect import KiteConnect

api_key = "5ww7lmqvrvf93773"
apisecret = "5urcu6ciqd1hgenq6v2lcl6baspz3xcn"
kite = KiteConnect(api_key=api_key)


import requests
r = requests.get(kite.login_url())
print(r.url)