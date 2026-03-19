import requests

LINE_TOKEN = "PUT_LINE_ACCESS_TOKEN"

def send_line_notify(message):
    url = "https://notify-api.line.me/api/notify"
    headers = {
        "Authorization": f"Bearer {LINE_TOKEN}"
    }
    data = {
        "message": message
    }
    requests.post(url, headers=headers, data=data)
