#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm


import json

if __name__ == '__main__':
    file_path = '/mnt/e/data/bill_ai/data/案例3.txt'
    f = open(file_path, 'r')
    json_data = json.load(f)
    print('aaa')