#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm

import requests
import os
import json
req_urls = 'http://10.60.44.95:3132/bill_AI'
# req_urls = 'http://127.0.0.1:3121/bill_AI'
# req_urls2 = 'http://127.0.0.1:8787/bill_AI'
if __name__ == '__main__':
    data_dir = '/mnt/e/data/bill_ai/data/data2'
    file_name_list = os.listdir(data_dir)
    for i in range(1000):
        for file_name in file_name_list:
            file_path = os.path.join(data_dir, file_name)
            f = open(file_path, 'r')
            lines = f.readlines()
            data_json_str = lines[1]
            data_json = json.loads(data_json_str)
            pp = requests.post(req_urls, json=data_json).text
            pp_data = json.loads(pp)

            # pp2 = requests.post(req_urls2, json=data_json).text
            # pp_data2 = json.loads(pp2)
            print('***************************************************************************')
            print('mode:______{}'.format(data_json['sortmode']))
            print('file:____{}'.format(file_name))
            print('batchNo:_____{}'.format(data_json['batchNo']))
            print('time1:_____{}'.format(pp_data['time']))
            # print('time2:_____{}'.format(pp_data2['time']))
            print('left_pay1:_____{}'.format(pp_data["schemes"]['leftpayamount']))
            # print('left_pay2:_____{}'.format(pp_data2["schemes"]['leftpayamount']))