#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm

import grequests
import json
if __name__ == '__main__':
    file_path = '/mnt/e/data/bill_ai/data/kka/comboApiLog000367917289.txt'
    json_data = json.load(open(file_path, 'r'))
    # urls = ["http://www.baidu.com", "https://www.hao123.com", "https://www.taobao.com"]
    req = [grequests.post('http://127.0.0.1:3121/bill_AI_batch_new', json =json_data) for i in range(10)]
    resp = grequests.map(req, size=10)  # 10个并发
    print(resp)
