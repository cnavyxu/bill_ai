import requests
import json
import os
url = "http://10.60.44.190:3266/v2/bill_AI_batch"

if __name__ == '__main__':
    root_path = '/mnt/e/项目/小贝/测试/0725/hdfsdsdfsdf/fei'
    name_list = os.listdir(root_path)
    for name in name_list:
        f = open(os.path.join(root_path, name))
        json_data = json.load(f)
        headers = {
          'Content-Type': 'application/json'
        }
        response = requests.request("POST", url, headers=headers, json = json_data)
        print(response.text)
