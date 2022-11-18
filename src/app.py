#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm

from fastapi import FastAPI, Request, UploadFile, File, BackgroundTasks, Depends
from schema import SingleBill,BatchBill
import math
import random
import conf
import db
import time
app = FastAPI()


def define_payamount(payamount, com_max):
    if payamount<com_max:
        return payamount, 1.0
    else:
        return com_max, payamount/com_max



def define_batch_payamount(pay_ord_list, com_max):
    pay_max = 0
    for pay_ord_blob in pay_ord_list:
        if pay_ord_blob['amount']>pay_max:
            pay_max = pay_ord_blob['amount']


    pay_map = {}
    pay_map_raw = {}
    if pay_max<com_max:
        ratio = 1.0
    else:
        ratio = pay_max/com_max


    for pay_ord_blob in pay_ord_list:
        pay_map_raw[pay_ord_blob['id']] = pay_ord_blob['amount']
        pay_map[pay_ord_blob['id']] = pay_ord_blob['amount']/ratio



    return min(com_max, pay_max), ratio, pay_map, pay_map_raw


def wrap_bills(bills, sortmode, cut_ratio):
    cut_num = 0.0
    new_bill_list = []
    id2amount_map = {}
    for bill in bills:
        cut_amount_i =  bill['amount']/cut_ratio
        cut_num += cut_amount_i-int(cut_amount_i)
        id2amount_map[bill['id']] = bill['amount']
        c_bill = db.bill_element(bill['id'], math.ceil(cut_amount_i), bill['amount'])
        new_bill_list.append(c_bill)

    if sortmode in [1, 2, 3]:
        best = True
    else:
        best = False


    if sortmode in [0, 1, 2]:
        new_bill_list =  sorted(new_bill_list, key=lambda a:a.amount)
    else:
        random.shuffle(new_bill_list)
    return id2amount_map, new_bill_list, best



@app.post('/bill_AI', description='单次配票模式')
async def bill_ai(input:SingleBill):
    t1 = time.time()
    payamount = input.payamount
    payamount_def, cut_ratio = define_payamount(payamount, conf.COMPUTE_MAX)
    bills = input.bills
    id2amount_map, new_bill_list, is_best =  wrap_bills(bills, input.sortmode, cut_ratio)
    st =  db.db_process_v2(new_bill_list, int(payamount_def),  int(input.residual),  is_best, payamount)
    t2 = time.time()
    schemes = {
        'payment_order_id':'',
        'payamount':payamount,
        'leftpayamount':payamount - st.amount_sum,
        'billids':[p.id for p in st.detail]
    }
    return {'success':1, 'schemes':schemes, 'time':t2-t1}
    # return {'aaa'}


@app.post('/bill_AI_batch', description='批量配票模式')
async def bill_ai_batch(input: BatchBill):
    t1 = time.time()
    payment_order_id = input.payment_order_list
    payamount_def, cut_ratio, pay_map, pay_map_raw =  define_batch_payamount(payment_order_id, conf.COMPUTE_MAX)
    bills = input.bills
    id2amount_map, new_bill_list, is_best = wrap_bills(bills, input.sortmode, cut_ratio)
    res = db.batch_db_process_v2(new_bill_list, int(input.residual), is_best, pay_map, pay_map_raw)

    schemas = []
    for ord_name in res:
        blob = {}
        blob['payment_order_id'] = ord_name
        blob['payamount'] = res[ord_name].amount_sum
        blob['leftpayamount'] = pay_map_raw[ord_name] - res[ord_name].amount_sum
        blob['billids'] = [ t.id for t in res[ord_name].detail]
        schemas.append(blob)
    t2 = time.time()
    return {'success':1, 'schemes':schemas, 'total_time':t2-t1, 'completed_num': len(payment_order_id)}
    # print('aaa')