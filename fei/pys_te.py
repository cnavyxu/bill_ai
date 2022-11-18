#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm

from openpyxl import load_workbook
import requests
import os


def download(save_dir, url):
    req = requests.get(url)
    filename = url.split('/')[-1]
    if req.status_code != 200:
        print('下载异常')
        return
    try:
        with open(os.path.join(save_dir, filename+'.txt'), 'wb') as f:
            # req.content为获取html的内容
            f.write(req.content)
            print('下载成功')
    except Exception as e:
        print(e)

if __name__ == '__main__':
    save_dir = '/mnt/e/data/bill_ai/data/data'
    xlsx_path = '/mnt/e/data/bill_ai/data/external_ats_api_log.xlsx'
    wb = load_workbook(xlsx_path)
    sheets = wb.worksheets
    sheet1 = sheets[0]
    ts = sheet1['N']
    for s in ts[1:]:
        download(save_dir, s.value)
    print('aaa')
