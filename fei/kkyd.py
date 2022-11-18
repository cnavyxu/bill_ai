#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm
import json
if __name__ == '__main__':
    path = '/mnt/e/data/bill_ai/data/da/gg0.txt'
    save_path = '/mnt/e/data/bill_ai/data/da/gg_gai.txt'
    fw = open(save_path, 'w')
    f = open(path, 'r')
    json_data =  json.load(f)
    bills = json_data['bills']
    bills = sorted(bills, key=lambda k:k['amount'])
    for bill in bills:
        fw.write('{}\t{}\n'.format(bill['id'], bill['amount']))
    print('aaa')
