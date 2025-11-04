#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm
import json

if __name__ == '__main__':
    f = open('/mnt/e/data/bill_ai/data/da/tt1.txt', 'r')
    fw = open('/mnt/e/data/bill_ai/data/da/tt1_fo.txt', 'w')
    json_lot = json.load(f)
    bills = json_lot['bills']
    for bill in bills:
        line = '{}\t{}\n'.format(bill['id'], bill['amount'])
        fw.write(line)
    print('aaa')