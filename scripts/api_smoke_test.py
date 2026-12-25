from urllib.request import urlopen, Request
import json

def get(url):
    with urlopen(url) as r:
        return r.status, json.loads(r.read().decode())

def post(url, data):
    body = json.dumps(data).encode('utf-8')
    req = Request(url, data=body, headers={'Content-Type':'application/json'})
    with urlopen(req) as r:
        return r.status, json.loads(r.read().decode())

def delete(url):
    req = Request(url, method='DELETE')
    with urlopen(req) as r:
        return r.status, json.loads(r.read().decode())

print('menu', get('http://127.0.0.1:5000/api/menu')[0])
print('staff menu', get('http://127.0.0.1:5000/api/staff/menu-items')[0])
print('user loyalty', get('http://127.0.0.1:5000/api/users/1/loyalty')[1])
status, body = post('http://127.0.0.1:5000/api/staff/menu-items', {'name':'Auto Test', 'category':'Test', 'price':5, 'stock':10, 'image':'images/default-food.jpg', 'calories':120, 'is_available':1})
print('add', status, body)
if status == 201:
    item = body.get('id')
    print('update', post(f'http://127.0.0.1:5000/api/staff/menu-items/{item}', {'name':'Auto Test 2', 'category':'Test','price':6,'stock':12,'image':'images/default-food.jpg','calories':130,'is_available':1})[0])
    print('delete', delete(f'http://127.0.0.1:5000/api/staff/menu-items/{item}')[0])
