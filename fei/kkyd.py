#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm
import json
if __name__ == '__main__':
    path = '/mnt/e/data/bill_ai/data/data2/comboApiLog001197445916.txt'
    save_path = '/mnt/e/data/bill_ai/data/da/bba2.txt'
    fw = open(save_path, 'w')
    f = open(path, 'r')
    lines = f.readlines()
    json_data = json.loads(lines[1])
    bills = json_data['bills']
    bills = sorted(bills, key=lambda k: k['amount'])
    for bill in bills:
        fw.write('{}\t{}\n'.format(bill['id'], bill['amount']))
    print('aaa')
