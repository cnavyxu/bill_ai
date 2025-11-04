#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm


from fastapi import FastAPI, Request, UploadFile, File, BackgroundTasks, Depends
from fastapi.encoders import jsonable_encoder
from schema import SingleBill, BatchBill, BatchBillNew, SingleBillV2, BatchBillNewV2, SingleBillDiscount, SingleBillV3, BatchBillV3
from fastapi import APIRouter
import math
import random
import conf
import time
import json
import gc
import os
import db
import db_utils
app = FastAPI()
DEBUG_DIR = '../fei'
base_router = APIRouter()

def define_payamount(payamount, com_max, residual=0):
    if residual <= 1:
        if payamount < com_max:
            return payamount, 1.0
        else:
            return com_max, payamount/com_max
    else:
        tmp = int(conf.SPAN_RATIO*payamount/residual)
        if tmp >= com_max:
            return com_max, payamount/com_max

        elif tmp < conf.F_NUM_MIN:
            cels = min(payamount, conf.F_NUM_MIN)
            return cels, payamount/cels

        else:
            return tmp, payamount/tmp



def set_filter_bill(bill_list, used_set):
    res = []
    for bill in bill_list:
        if bill['id'] in used_set:
            continue
        res.append(bill)
    return res


def define_batch_payamount(pay_ord_list, com_max):
    pay_max = 0
    for pay_ord_blob in pay_ord_list:
        if pay_ord_blob['amount'] > pay_max:
            pay_max = pay_ord_blob['amount']


    pay_map = {}
    pay_map_raw = {}
    if pay_max < com_max:
        ratio = 1.0
    else:
        ratio = pay_max/com_max


    for pay_ord_blob in pay_ord_list:
        pay_map_raw[pay_ord_blob['id']] = pay_ord_blob['amount']
        pay_map[pay_ord_blob['id']] = pay_ord_blob['amount']/ratio



    return min(com_max, pay_max), ratio, pay_map,  pay_map_raw



def succeed_2000_process(bills, max_residul, payment):
    if len(bills) <= 2000 and payment <= conf.MAX_RESIDULE//2:
        return [], bills, 0
    bill_len = len(bills)
    if bill_len == 0:
        return [], [], 0
    sorted_bill = sorted(bills, key=lambda k: k['amount'])
    media_amount = sorted_bill[int(bill_len/3)]['amount'] + sorted_bill[int(bill_len*2/3)]['amount']

    max_residul_shift = min(max_residul, media_amount*conf.FILTER_LEFT_NUM)
    res = []
    new_bills = []
    sum_payment = 0
    for i, bill in enumerate(bills):
        if sum_payment + bill['amount'] < payment - max_residul_shift:
            res.append(bill)
            sum_payment += bill['amount']
        else:
            for t in bills[i:]:
                new_bills.append(t)
            break
    return res, new_bills, sum_payment    # 选中的bill 剩下的bill 选中的金额总计


def succeed_2000_process_v2(bills, max_residul, payment):
    if len(bills) <= 2000 and payment <= conf.MAX_RESIDULE//2:
        return [], bills, 0
    bill_len = len(bills)
    if bill_len == 0:
        return [], [], 0
    sorted_bill = sorted(bills, key=lambda k: k['usableAmount'])
    media_amount = sorted_bill[int(bill_len/3)]['usableAmount'] + sorted_bill[int(bill_len*2/3)]['usableAmount']

    max_residul_shift = min(max_residul, media_amount*conf.FILTER_LEFT_NUM)
    res = []
    new_bills = []
    sum_payment = 0
    for i, bill in enumerate(bills):
        if sum_payment + bill['usableAmount'] < payment - max_residul_shift:
            res.append(bill)
            sum_payment += bill['usableAmount']
        else:
            for t in bills[i:]:
                new_bills.append(t)
            break
    return res, new_bills, sum_payment


def wrap_bills_discount(bills, sortmode, cut_ratio, is_split=0):
    if len(bills) >= 2000:
        bills_choice = random.sample(bills, k=2000)
    else:
        bills_choice = bills

    cut_num = 0.0
    new_bill_list = []
    id2amount_map = {}
    for bill in bills_choice:
        cut_amount_i = bill['amount']/cut_ratio
        cut_num += cut_amount_i-int(cut_amount_i)
        if bill['id'] in id2amount_map:
            print(bill['id'])
            continue
        id2amount_map[bill['id']] = bill['amount']
        c_bill = db.bill_element(bill['id'], math.ceil(cut_amount_i), bill['amount'])
        new_bill_list.append(c_bill)
    return id2amount_map, new_bill_list


def wrap_bills(bills, sortmode, cut_ratio, is_split=0):

    if len(bills) >= 2000:
        # step1_bills, bills_choice, step1_payment = succeed_2000_process(bills, 100000000, payment)
        bills_choice = random.sample(bills, k=2000)
    else:
        step1_bills = []
        step1_payment = 0
        bills_choice = bills

    cut_num = 0.0
    new_bill_list = []
    id2amount_map = {}
    for bill in bills_choice:
        cut_amount_i = bill['amount']/cut_ratio
        cut_num += cut_amount_i-int(cut_amount_i)
        if bill['id'] in id2amount_map:
            print(bill['id'])
            continue
        id2amount_map[bill['id']] = bill['amount']
        c_bill = db.bill_element(bill['id'], math.ceil(cut_amount_i), bill['amount'])
        new_bill_list.append(c_bill)

    if sortmode in [1, 2, 3]:
        best = True
    else:
        best = False

    if sortmode in [1, 2, 4]:
        new_bill_list = sorted(new_bill_list, key=lambda a: a.amount)
    else:
        random.shuffle(new_bill_list)
    return id2amount_map, new_bill_list, best


def wrap_bills_v2(bills, sortmode, cut_ratio, is_split='0'):
    if len(bills) >= 2000:
        nt = list(range(len(bills)))
        pt = random.sample(nt, k=2000)
        bills = [bills[c] for c in pt]
    cut_num = 0.0
    new_bill_list = []
    id2amount_map = {}
    for bill in bills:
        cut_amount_i = bill['usableAmount']/cut_ratio
        cut_num += cut_amount_i-int(cut_amount_i)
        # if bill['isSplit'] == is_split:
        id2amount_map[bill['id']] = bill['usableAmount']
        c_bill = db.bill_element(bill['id'], math.ceil(cut_amount_i), bill['usableAmount'])
        new_bill_list.append(c_bill)

    if sortmode in [1, 2, 3]:
        best = True
    else:
        best = False

    if sortmode in [1, 2, 4]:
        new_bill_list = sorted(new_bill_list, key=lambda a: a.amount)
    else:
        random.shuffle(new_bill_list)
    return id2amount_map, new_bill_list, best


def wrap_bills_v2_fenduan(bills, sortmode, cut_ratio, is_split='0'):
    if len(bills) >= 2000:
        nt = list(range(len(bills)))
        pt = random.sample(nt, k=2000)
        bills = [bills[c] for c in pt]
    cut_num = 0.0
    new_bill_list = []
    id2amount_map = {}
    for bill in bills:
        cut_amount_i = bill['usableAmount']/cut_ratio
        cut_num += cut_amount_i-int(cut_amount_i)
        # if bill['isSplit'] == is_split:
        id2amount_map[bill['id']] = bill['usableAmount']
        c_bill = db.bill_element(bill['id'], math.ceil(cut_amount_i), bill['usableAmount'])
        new_bill_list.append(c_bill)

    if sortmode in [1, 2, 3]:
        best = True
    else:
        best = False

    # if sortmode in [1, 2, 4]:
    #     new_bill_list = sorted(new_bill_list, key=lambda a: a.amount)
    # else:
    #     random.shuffle(new_bill_list)
    return id2amount_map, new_bill_list, best


def split_bill(bills):
    res_split = []
    res_old = []
    res_new = []
    for bill in bills:
        if bill.get('isSplit', '0') == '1':
            res_split.append(bill)
        else:
            if bill.get('childBillFrom', None) is None and bill.get('childBillTo', None) is None:
                res_old.append(bill)
            else:
                res_new.append(bill)
    return res_split, res_old, res_new


def get_bill_map(bills):
    res = {}
    for bill in bills:
        res[bill['id']] = bill
    return res


def update_bill_span(start, end, use_amount):
    #输入start 为 整数, end 为整数, use_amount 为浮点数
    if start is None or end is None:
        return (start, end)
    else:
        dd = int(use_amount*100)
        start = start + dd

    return (start, end)



def wrap_bill_ai_v2_res_presplit(schemes_step2, bills_map, left_bill_split, step1_res_bills, minSplitAmount, residual, payment, is_best=False):
    candi_map = {}
    #这边约定票据用完了就赋值None
    res = schemes_step2
    res_bills = []
    leftpayamount = schemes_step2['leftpayamount']
    for bill in step1_res_bills:
        tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None, 'childBillTo': None}
        res_bills.append(tmp)
    for bill_ss in schemes_step2['billids']:
        bill_id = bill_ss
        ch_bill = bills_map[bill_id]
        tmp = {'id': ch_bill['id'], 'useAmount': ch_bill['usableAmount'], 'childBillFrom': None, 'childBillTo': None}
        res_bills.append(tmp)
    res.pop('billids')
    sorted_left_bill_split = sorted(left_bill_split, key=lambda k: k['usableAmount'])
    for bill in sorted_left_bill_split:
        if leftpayamount <= 0.001:
            break
        if not is_best:
            if leftpayamount <= residual:
                break
        # if leftpayamount <= minSplitAmount:
        #     break
        if bill['usableAmount'] <= leftpayamount + 0.001:
            bill['childBillFrom'] = None
            bill['childBillTo'] = None
            tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None,
                   'childBillTo': None}
            res_bills.append(tmp)
            leftpayamount = leftpayamount - bill['usableAmount']


            candi_map[bill['id']] = bill['usableAmount']

        else:
            if bill['usableAmount']-leftpayamount + 0.001 < minSplitAmount:
                # if bill['usableAmount'] - leftpayamount + residual+0.001 > minSplitAmount:
                #     tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'] - minSplitAmount, 'childBillFrom': None,
                #            'childBillTo': None}
                #     leftpayamount = leftpayamount - (bill['usableAmount'] - minSplitAmount)
                #     res_bills.append(tmp)
                #     continue
                # else:
                continue
            tmp = {'id': bill['id'], 'useAmount': leftpayamount, 'childBillFrom': None,
                   'childBillTo': None}
            res_bills.append(tmp)
            leftpayamount = 0


            candi_map[bill['id']] = leftpayamount

    if (not is_best):
        if leftpayamount > residual:
            leftpayamount = payment
            res_bills = []
        res['leftpayamount'] = leftpayamount
        res['billVos'] = res_bills
    else:
        res['leftpayamount'] = leftpayamount
        res['billVos'] = res_bills
    return res, candi_map




def wrap_bill_ai_v2_res(schemes_step2, bills_map, left_bill_split, step1_res_bills, minSplitAmount, residual, payment, is_best=False, candi_used=None):
    #这边约定票据用完了就赋值None
    res = schemes_step2
    res_bills = []
    leftpayamount = schemes_step2['leftpayamount']
    for bill in step1_res_bills:
        tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None, 'childBillTo': None}
        res_bills.append(tmp)
    for bill_ss in schemes_step2['billids']:
        bill_id = bill_ss
        ch_bill = bills_map[bill_id]
        tmp = {'id': ch_bill['id'], 'useAmount': ch_bill['usableAmount'], 'childBillFrom': None, 'childBillTo': None}
        res_bills.append(tmp)
    res.pop('billids')
    sorted_left_bill_split = sorted(left_bill_split, key=lambda k: k['usableAmount'])

    for bill in sorted_left_bill_split:
        if leftpayamount <= 0.001:
            break
        if not is_best:
            if leftpayamount <= residual:
                break
        # if leftpayamount <= minSplitAmount:
        #     break
        if bill['usableAmount'] <= leftpayamount + 0.001:
            bill['childBillFrom'] = None
            bill['childBillTo'] = None
            tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None,
                   'childBillTo': None}
            res_bills.append(tmp)
            leftpayamount = leftpayamount - bill['usableAmount']

            if not candi_used is None:
                candi_used.append(bill['id'])

        else:
            if bill['usableAmount']-leftpayamount + 0.001 < minSplitAmount:
                # if bill['usableAmount'] - leftpayamount + residual+0.001 > minSplitAmount:
                #     tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'] - minSplitAmount, 'childBillFrom': None,
                #            'childBillTo': None}
                #     leftpayamount = leftpayamount - (bill['usableAmount'] - minSplitAmount)
                #     res_bills.append(tmp)
                #     continue
                # else:
                continue
            tmp = {'id': bill['id'], 'useAmount': leftpayamount, 'childBillFrom': None,
                   'childBillTo': None}
            res_bills.append(tmp)
            leftpayamount = 0

            if not candi_used is None:
                candi_used.append(bill['id'])

    if (not is_best):
        if leftpayamount > residual:
            leftpayamount = payment
            res_bills = []
        res['leftpayamount'] = leftpayamount
        res['billVos'] = res_bills
    else:
        res['leftpayamount'] = leftpayamount
        res['billVos'] = res_bills
    return res


def filter_res_bills(bills, st_res):
    res = []
    tmp = []
    for bill in st_res.detail:
        tmp.append(bill.id)
    for bill in bills:
        if bill['id'] in tmp:
            continue
        else:
            res.append(bill)
    return res



def is_success(schema, is_best, residual):
    if not is_best:
        if schema['leftpayamount'] > residual + 0.01:
            return False
    return True



def save_new_list(new_bill_list):
    f = open('/mnt/e/dd.txt', 'w')
    for bill in new_bill_list:
        id = bill.id
        mon = bill.amount
        line_w = str(id) + '\t' + str(mon) + '\n'
        f.write(line_w)


@base_router.post('/bill_AI_v2', description='单次配票模式')
async def bill_ai_v2(input: SingleBillV2):
    print('sortmode___{}, payment____{}, bill_Bum____{}'.format(input.sortmode, input.payamount, len(input.bills)))
    payamount = input.payamount
    bills = input.bills
    for bill in bills:
        if not 'isSplit' in bill:
            bill['isSlit'] = False
        if not 'childBillFrom' in bill:
            bill['childBillFrom'] = None
        if not 'childBillTo' in bill:
            bill['childBillTo'] = None
        if not 'usableAmount' in bill:
            bill['usableAmount'] = float(bill['amount'])
        bill["usableAmount"] = float(bill["usableAmount"])



    tmp_all = []
    res_split_bills, res_old_bills, res_new_bills = split_bill(bills)   #默认
    tmp_all.extend(res_old_bills)
    tmp_all.extend(res_new_bills)
    tmp_all.extend(res_split_bills)
    for bill in tmp_all:
        if input.payamount - conf.EPS < bill['usableAmount'] < input.payamount + conf.EPS:
            tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None,
                   'childBillTo': None}
            if input.sortmode in [0, 1, 2, 3, 4]:
                schemes_step2 = {
                    'payment_order_id': '',
                    'payamount': input.payamount,
                    'leftpayamount': 0,
                    'billVos': [tmp],
                    'residual': input.residual,
                    'minSplitAmount': input.minSplitAmount
                }
                return {'success': 1,  'schemes': schemes_step2}

    step1_bills_no_split, left_bills_old, step1_payment = succeed_2000_process_v2(res_old_bills, conf.MAX_RESIDULE//2, payamount)
    iis = payamount - step1_payment

    step1_bills_new, left_bills_new, step2_payment = succeed_2000_process_v2(res_new_bills,
                                                                                       conf.MAX_RESIDULE // 2,
                                                                                       iis)
    iis = iis - step2_payment

    step1_bills_split, left_bills_split, step3_payment = succeed_2000_process_v2(res_split_bills, conf.MAX_RESIDULE//2, iis)
    iis = iis - step3_payment

    if input.sortmode in [1, 2, 3]:
        payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, 0)
    else:
        payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, input.residual)


    if input.sortmode in [1, 2, 4]:
        left_bills_new = sorted(left_bills_new, key=lambda a: a['usableAmount'])
        left_bills_old = sorted(left_bills_old, key=lambda a: a['usableAmount'])
        left_bills_split = sorted(left_bills_split, key=lambda a: a['usableAmount'])
    else:
        random.shuffle(left_bills_new)
        random.shuffle(left_bills_old)
        random.shuffle(left_bills_split)


    left_bills_all = []
    left_bills_all.extend(left_bills_split)
    left_bills_all.extend(left_bills_new)
    left_bills_all.extend(left_bills_old)




    bills_map = {}
    for bill in left_bills_all:
        bills_map[bill['id']] = bill



    id2amount_map, new_bill_list, is_best = wrap_bills_v2_fenduan(left_bills_all, input.sortmode, cut_ratio, '0')
    step1_res_bills = [pp  for pp in step1_bills_no_split] + [pp for pp in step1_bills_new] + [pp for pp in step1_bills_split]
    # if len(new_bill_list) == 0 or payamount <= input.residual:
    if len(new_bill_list) == 0:
        schemes_step2 = {
            'payment_order_id': '',
            'payamount': iis,
            'leftpayamount': iis,
            'billids': [],
            'residual': input.residual,
            'minSplitAmount': input.minSplitAmount
        }
    else:
        resl = input.residual
        if input.residual >= 214748364:
            resl = 214748364
        # save_new_list(new_bill_list)
        st = db.db_process_v2(new_bill_list, int(payamount_def), int(resl), is_best, iis, int(0))
        schemes_step2 = {
            'payment_order_id': '',
            'payamount': payamount,
            'leftpayamount': iis - st.amount_sum,
            'billids': [p.id for p in st.detail],
            'residual': input.residual,
            'minSplitAmount': input.minSplitAmount
        }
        left_bills_new = filter_res_bills(left_bills_new, st)
        left_bills_old = filter_res_bills(left_bills_old, st)
        left_bills_split = filter_res_bills(left_bills_split, st)


    left_bills_no_split = []
    left_bills_no_split.extend(left_bills_old)
    left_bills_no_split.extend(left_bills_new)
    leftpayamount = schemes_step2['leftpayamount']

    sorted_left_bills_no_split = sorted(left_bills_no_split, key=lambda a: a['usableAmount'])
    for tt in sorted_left_bills_no_split:
        if input.sortmode in [0, 4]:
            if leftpayamount <= input.residual:
                break
        if tt['usableAmount'] <= leftpayamount + conf.EPS:
            schemes_step2['billids'].append(tt['id'])
            leftpayamount = leftpayamount - tt['usableAmount']



        else:
            break
    schemes_step2['leftpayamount'] = leftpayamount


    res = wrap_bill_ai_v2_res(schemes_step2, bills_map, left_bills_split, step1_res_bills, input.minSplitAmount, input.residual, payamount, is_best)

    at = is_success(schemes_step2, is_best, input.residual)
    res['leftpayamount'] = round(res['leftpayamount'], 2)
    billvos = res['billVos']
    for bill in billvos:
        bill['useAmount'] = round(bill['useAmount'], 2)

    return {'success': int(at),  'schemes': res}







@base_router.post('/bill_AI_discount', description='单次配票模式')
async def bill_ai_discount(input: SingleBillDiscount):
    print('sortmode___{}, payment____{}, bill_Bum____{}'.format(input.sortmode, input.payamount, len(input.bills)))
    payamount = input.payamount
    bills = input.bills
    bill_num = input.bill_num
    t1 = time.time()
    for bill in bills:
        if input.payamount - conf.EPS < bill['amount'] < input.payamount + conf.EPS:
            t2 = time.time()
            tmp = {'id': bill['id']}
            schemes_step2 = {
                'payment_order_id': input.payment_order_id,
                'payamount': input.payamount,
                'leftpayamount': 0,
                'billids': [tmp['id']],
                'time': t2 - t1
            }
            return {'success': 1,  'schemes': schemes_step2}


    payamount_def, cut_ratio = define_payamount(payamount, conf.COMPUTE_MAX)


    bills_map = {}
    for bill in bills:
        bills_map[bill['id']] = bill

    id2amount_map, new_bill_list = wrap_bills_discount(bills, 0, cut_ratio)


    if len(new_bill_list) == 0:
        schemes_step2 = {
            'payment_order_id': '',
            'payamount': payamount,
            'leftpayamount': -1*payamount,
            'billids': [],
        }
    else:
        resl = input.residual
        if input.residual >= 214748364:
            resl = 214748364
        # save_new_list(new_bill_list)
        st = db.db_process_discount(new_bill_list, int(payamount_def), int(resl), payamount, bill_num, int(0))
        schemes_step2 = {
            'payment_order_id': '',
            'payamount': payamount,
            'leftpayamount': st.amount_sum - payamount,
            'billids': [],
        }
        # schemes_step2['payamount'] = st.amount_sum
        for bill_pl in st.detail:
            schemes_step2['billids'].append(bill_pl.id)
    t2 = time.time()
    schemes_step2['time'] = t2-t1
    if schemes_step2['leftpayamount'] < -0.0001:
        return {'success': 0,  'schemes': schemes_step2}
    else:
        return {'success': 1,  'schemes': schemes_step2}





@base_router.post('/bill_AI', description='单次配票模式')
async def bill_ai(input: SingleBill):
    print('sortmode___{}, payment____{}, bill_Bum____{}'.format(input.sortmode, input.payamount, len(input.bills)))
    t1 = time.time()
    payamount = input.payamount
    bills = input.bills
    random.shuffle(bills)
    step1_bills, left_bills, step1_payment = succeed_2000_process(bills, 100000000, payamount)   #暂时先选1e
    iis = float(payamount - step1_payment)
    if input.sortmode in [1, 2, 3]:
        payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, 0)
    else:
        payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, input.residual)
    id2amount_map, new_bill_list, is_best = wrap_bills(left_bills, input.sortmode, cut_ratio)
    if len(new_bill_list) == 0 or input.payamount <= input.residual:
        t2 = time.time()
        schemes = {
            'payment_order_id': '',
            'payamount': payamount,
            'leftpayamount': payamount,
            'billids': [],
        }
        return {'success': 1, 'schemes': schemes, 'time': t2 - t1}
    resl = input.residual
    if input.residual >= 214748364:
        resl = 214748364

    #todo 这样

    st = db.db_process_v2(new_bill_list, int(payamount_def), int(resl),  True, iis, int(0))
    if (not is_best) and iis - st.amount_sum >= input.residual:
        schemes = {
            'payment_order_id': '',
            'payamount': payamount,
            'leftpayamount': payamount,
            'billids': [],

        }
    else:

        schemes = {
            'payment_order_id': '',
            'payamount': payamount,
            'leftpayamount': iis - st.amount_sum,
            'billids': [p.id for p in st.detail] + [pp['id'] for pp in step1_bills]
        }
    t2 = time.time()
    return {'success': 1, 'schemes': schemes, 'time': t2-t1}





@base_router.post('/bill_AI_batch_new_v2_presplit', description='新的批量票据处理接口')
async def bill_ai_batch_new_v2_presplit(input: BatchBillNewV2):
    payment_order_list = input.payment_order_list
    complete_num = 0
    all_bill_map = {}
    for single_pay_blob in payment_order_list:
        for bill in single_pay_blob['bills']:
            if not bill['id'] in all_bill_map:
                all_bill_map[bill['id']] = bill

    print(input.sortmode)
    print(input.residual)
    # print(input.payment_order_list)
    used_set = set()
    schemas_all = []
    print('sortmode___{}, payment_len____{}'.format(input.sortmode, len(input.payment_order_list)))
    t1 = time.time()
    for k, payment_blob in enumerate(payment_order_list):
        payamount = payment_blob['amount']
        bills = payment_blob['bills']
        bills_filtered = set_filter_bill(bills, used_set)
        ### 适配 参数不对其
        for bill in bills_filtered:
            if not 'isSplit' in bill:
                bill['isSlit'] = False
            if not 'childBillFrom' in bill:
                bill['childBillFrom'] = None
            if not 'childBillTo' in bill:
                bill['childBillTo'] = None
            if not 'usableAmount' in bill:
                bill['usableAmount'] = float(bill['amount'])
            bill["usableAmount"] = float(bill["usableAmount"])

        tmp_all = []
        res_split_bills, res_old_bills, res_new_bills = split_bill(bills_filtered)
        tmp_all.extend(res_old_bills)
        tmp_all.extend(res_new_bills)
        tmp_all.extend(res_split_bills)

        schemes_step2 = {
            'payment_order_id': payment_blob['id'],
            'payamount': payamount,
            'leftpayamount': payamount,
            'billVos': [],
            'residual': input.residual,
            'minSplitAmount': input.minSplitAmount
        }

        for bill in tmp_all:
            if payamount - conf.EPS < bill['usableAmount'] < payamount + conf.EPS:
                tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None,
                       'childBillTo': None}
                if input.sortmode in [0, 1, 2, 3, 4]:
                    schemes_step2['billVos'].append(tmp)
                    schemes_step2['leftpayamount'] = 0
                    used_set.add(bill['id'])
                    all_bill_map[bill['id']]['usableAmount'] = 0
                    break


        if schemes_step2['leftpayamount'] < conf.EPS:
            schemas_all.append(schemes_step2)
            continue

        candi_used = []

        step1_bills_no_split, left_bills_old, step1_payment = succeed_2000_process_v2(res_old_bills, conf.MAX_RESIDULE // 2, payamount)
        iis = payamount - step1_payment

        for t in step1_bills_no_split:
            candi_used.append(t['id'])

        # candi_used.extend(step1_bills_no_split)

        step1_bills_new, left_bills_new, step2_payment = succeed_2000_process_v2(res_new_bills,
                                                                                 conf.MAX_RESIDULE // 2,
                                                                                    iis)
        iis = iis - step2_payment

        for t in step1_bills_new:
            candi_used.append(t['id'])
        # candi_used.extend(step1_bills_new)

        step1_bills_split, left_bills_split, step3_payment = succeed_2000_process_v2(res_split_bills,
                                                                                     conf.MAX_RESIDULE // 2, iis)
        iis = iis - step3_payment

        for t in step1_bills_split:
            candi_used.append(t['id'])


        # candi_used.extend(step1_bills_split)

        if input.sortmode in [1, 2, 3]:
            payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, 0)
        else:
            payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, input.residual)

        if input.sortmode in [1, 2, 4]:
            left_bills_new = sorted(left_bills_new, key=lambda a: a['usableAmount'])
            left_bills_old = sorted(left_bills_old, key=lambda a: a['usableAmount'])
            left_bills_split = sorted(left_bills_split, key=lambda a: a['usableAmount'])
        else:
            random.shuffle(left_bills_new)
            random.shuffle(left_bills_old)
            random.shuffle(left_bills_split)

        left_bills_all = []
        left_bills_all.extend(left_bills_split)
        left_bills_all.extend(left_bills_new)
        left_bills_all.extend(left_bills_old)

        bills_map = {}
        for bill in left_bills_all:
            bills_map[bill['id']] = bill

        id2amount_map, new_bill_list, is_best = wrap_bills_v2_fenduan(left_bills_all, input.sortmode, cut_ratio, '0')
        step1_res_bills = [pp for pp in step1_bills_no_split] + [pp for pp in step1_bills_new] + [pp for pp in
                                                                                                  step1_bills_split]
        if len(new_bill_list) == 0:
            schemes_step2 = {
                'payment_order_id': payment_blob['id'],
                'payamount': iis,
                'leftpayamount': iis,
                'billids': [],
                'residual': input.residual,
                'minSplitAmount': input.minSplitAmount
            }


        else:
            resl = input.residual
            if input.residual >= 214748364:
                resl = 214748364
            # save_new_list(new_bill_list)
            st = db.db_process_v2(new_bill_list, int(payamount_def), int(resl), is_best, iis, int(0))
            schemes_step2 = {
                'payment_order_id': payment_blob['id'],
                'payamount': payamount,
                'leftpayamount': iis - st.amount_sum,
                'billids': [p.id for p in st.detail],
                'residual': input.residual,
                'minSplitAmount': input.minSplitAmount
            }

            for ij_bill in st.detail:
                candi_used.append(ij_bill.id)

            left_bills_new = filter_res_bills(left_bills_new, st)
            left_bills_old = filter_res_bills(left_bills_old, st)
            left_bills_split = filter_res_bills(left_bills_split, st)

        left_bills_no_split = []
        left_bills_no_split.extend(left_bills_old)
        left_bills_no_split.extend(left_bills_new)
        leftpayamount = schemes_step2['leftpayamount']


        #用不可分割票据进行补齐
        sorted_left_bills_no_split = sorted(left_bills_no_split, key=lambda a: a['usableAmount'])
        for tt in sorted_left_bills_no_split:
            if input.sortmode in [0, 4]:
                if leftpayamount <= input.residual:
                    break
            if tt['usableAmount'] <= leftpayamount + conf.EPS:
                schemes_step2['billids'].append(tt['id'])
                leftpayamount = leftpayamount - tt['usableAmount']
                candi_used.append(tt['id'])
            else:
                break

        schemes_step2['leftpayamount'] = leftpayamount
        ### 这步干嘛 #todo 这边的输入好像不太对
        res, candi_map = wrap_bill_ai_v2_res_presplit(schemes_step2, bills_map, left_bills_split, step1_res_bills, input.minSplitAmount,
                                  input.residual, payamount, is_best)

        at = is_success(res, is_best, input.residual)
        if at == False:
            pass
        else:
            for id in candi_used:
                used_set.add(id)
            for id in candi_map:
                useable_amount_j = all_bill_map[id]['usableAmount']
                candi_use_j = candi_map[id]
                if useable_amount_j - candi_use_j < input.minSplitAmount + 0.001:
                    used_set.add(id)
                else:
                    all_bill_map[id]['usableAmount'] = all_bill_map[id]['usableAmount'] - candi_use_j


        res['leftpayamount'] = round(res['leftpayamount'], 2)
        billvos = res['billVos']
        for bill in billvos:
            bill['useAmount'] = round(bill['useAmount'], 2)
        schemas_all.append(res)

    for tpl in schemas_all:
        if len(tpl['billVos']) > 0:
            complete_num += 1
    t2 = time.time()
    return {'success': 1, 'schemes': schemas_all, 'total_time': t2 - t1, 'completed_num': complete_num}







@base_router.post('/bill_AI_batch_new_v2', description='新的批量票据处理接口')
async def bill_ai_batch_new_v2(input: BatchBillNewV2):
    complete_num = 0
    payment_order_list = input.payment_order_list
    print(input.sortmode)
    print(input.residual)
    # print(input.payment_order_list)
    used_set = set()
    schemas_all = []
    print('sortmode___{}, payment_len____{}'.format(input.sortmode, len(input.payment_order_list)))
    t1 = time.time()
    for k, payment_blob in enumerate(payment_order_list):
        payamount = payment_blob['amount']
        bills = payment_blob['bills']
        bills_filtered = set_filter_bill(bills, used_set)
        ### 适配 参数不对其
        for bill in bills_filtered:
            if not 'isSplit' in bill:
                bill['isSlit'] = False
            if not 'childBillFrom' in bill:
                bill['childBillFrom'] = None
            if not 'childBillTo' in bill:
                bill['childBillTo'] = None
            if not 'usableAmount' in bill:
                bill['usableAmount'] = float(bill['amount'])
            bill["usableAmount"] = float(bill["usableAmount"])

        tmp_all = []
        res_split_bills, res_old_bills, res_new_bills = split_bill(bills_filtered)
        tmp_all.extend(res_old_bills)
        tmp_all.extend(res_new_bills)
        tmp_all.extend(res_split_bills)

        schemes_step2 = {
            'payment_order_id': payment_blob['id'],
            'payamount': payamount,
            'leftpayamount': payamount,
            'billVos': [],
            'residual': input.residual,
            'minSplitAmount': input.minSplitAmount
        }

        for bill in tmp_all:
            if payamount - conf.EPS < bill['usableAmount'] < payamount + conf.EPS:
                tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None,
                       'childBillTo': None}
                if input.sortmode in [0, 1, 2, 3, 4]:
                    schemes_step2['billVos'].append(tmp)
                    schemes_step2['leftpayamount'] = 0
                    used_set.add(bill['id'])
                    break


        if schemes_step2['leftpayamount']< conf.EPS:
            schemas_all.append(schemes_step2)
            continue

        candi_used = []

        step1_bills_no_split, left_bills_old, step1_payment = succeed_2000_process_v2(res_old_bills, conf.MAX_RESIDULE // 2, payamount)
        iis = payamount - step1_payment

        for t in step1_bills_no_split:
            candi_used.append(t['id'])

        # candi_used.extend(step1_bills_no_split)

        step1_bills_new, left_bills_new, step2_payment = succeed_2000_process_v2(res_new_bills,
                                                                                 conf.MAX_RESIDULE // 2,
                                                                                    iis)
        iis = iis - step2_payment

        for t in step1_bills_new:
            candi_used.append(t['id'])
        # candi_used.extend(step1_bills_new)

        step1_bills_split, left_bills_split, step3_payment = succeed_2000_process_v2(res_split_bills,
                                                                                     conf.MAX_RESIDULE // 2, iis)
        iis = iis - step3_payment

        for t in step1_bills_split:
            candi_used.append(t['id'])

        # candi_used.extend(step1_bills_split)

        if input.sortmode in [1, 2, 3]:
            payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, 0)
        else:
            payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, input.residual)

        if input.sortmode in [1, 2, 4]:
            left_bills_new = sorted(left_bills_new, key=lambda a: a['usableAmount'])
            left_bills_old = sorted(left_bills_old, key=lambda a: a['usableAmount'])
            left_bills_split = sorted(left_bills_split, key=lambda a: a['usableAmount'])
        else:
            random.shuffle(left_bills_new)
            random.shuffle(left_bills_old)
            random.shuffle(left_bills_split)

        left_bills_all = []
        left_bills_all.extend(left_bills_split)
        left_bills_all.extend(left_bills_new)
        left_bills_all.extend(left_bills_old)

        bills_map = {}
        for bill in left_bills_all:
            bills_map[bill['id']] = bill

        id2amount_map, new_bill_list, is_best = wrap_bills_v2_fenduan(left_bills_all, input.sortmode, cut_ratio, '0')
        step1_res_bills = [pp for pp in step1_bills_no_split] + [pp for pp in step1_bills_new] + [pp for pp in
                                                                                                  step1_bills_split]
        if len(new_bill_list) == 0:
            schemes_step2 = {
                'payment_order_id': payment_blob['id'],
                'payamount': iis,
                'leftpayamount': iis,
                'billids': [],
                'residual': input.residual,
                'minSplitAmount': input.minSplitAmount
            }


        else:
            resl = input.residual
            if input.residual >= 214748364:
                resl = 214748364
            # save_new_list(new_bill_list)
            st = db.db_process_v2(new_bill_list, int(payamount_def), int(resl), is_best, iis, int(0))
            schemes_step2 = {
                'payment_order_id': payment_blob['id'],
                'payamount': payamount,
                'leftpayamount': iis - st.amount_sum,
                'billids': [p.id for p in st.detail],
                'residual': input.residual,
                'minSplitAmount': input.minSplitAmount
            }

            for ij_bill in st.detail:
                candi_used.append(ij_bill.id)

            left_bills_new = filter_res_bills(left_bills_new, st)
            left_bills_old = filter_res_bills(left_bills_old, st)
            left_bills_split = filter_res_bills(left_bills_split, st)

        left_bills_no_split = []
        left_bills_no_split.extend(left_bills_old)
        left_bills_no_split.extend(left_bills_new)
        leftpayamount = schemes_step2['leftpayamount']


        #用不可分割票据进行补齐
        sorted_left_bills_no_split = sorted(left_bills_no_split, key=lambda a: a['usableAmount'])
        for tt in sorted_left_bills_no_split:
            if input.sortmode in [0, 4]:
                if leftpayamount <= input.residual:
                    break
            if tt['usableAmount'] <= leftpayamount + conf.EPS:
                schemes_step2['billids'].append(tt['id'])
                leftpayamount = leftpayamount - tt['usableAmount']
                candi_used.append(tt['id'])
            else:
                break

        schemes_step2['leftpayamount'] = leftpayamount
        res = wrap_bill_ai_v2_res(schemes_step2, bills_map, left_bills_split, step1_res_bills, input.minSplitAmount,
                                  input.residual, payamount, is_best, candi_used = candi_used)

        at = is_success(schemes_step2, is_best, input.residual)
        if at == False:
            pass
        else:
            for id in candi_used:
                used_set.add(id)

        res['leftpayamount'] = round(res['leftpayamount'], 2)
        billvos = res['billVos']
        for bill in billvos:
            bill['useAmount'] = round(bill['useAmount'], 2)


        schemas_all.append(res)

    for tpl in schemas_all:
            if len(tpl['billVos']) > 0:
                complete_num += 1
    t2 = time.time()
    return {'success': 1, 'schemes': schemas_all, 'total_time': t2 - t1, 'completed_num': complete_num}













@base_router.post('/bill_AI_batch_new', description='新的批量票据处理接口')
async def bill_ai_batch_new(input: BatchBillNew):
    payment_order_list = input.payment_order_list
    print(input.sortmode)
    print(input.residual)
    # print(input.payment_order_list)
    used_set = set()
    schemas = []
    complete_num = 0
    print('sortmode___{}, payment_len____{}'.format(input.sortmode, len(input.payment_order_list)))
    t1 = time.time()
    for k, payment_blob in enumerate(payment_order_list):
        payamount = payment_blob['amount']
        bills = payment_blob['bills']
        random.shuffle(bills)
        bills_filtered = set_filter_bill(bills, used_set)
        step1_bills, left_bills_filtered, step1_payment = succeed_2000_process(bills_filtered, 100000000, payamount)
        for t_bill in step1_bills:
            used_set.add(t_bill['id'])
        iis = float(payamount - step1_payment)

        if input.sortmode in [1, 2, 3]:
            payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, 0)
        else:
            payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, input.residual)
        id2amount_map, new_bill_list, is_best = wrap_bills(left_bills_filtered, input.sortmode, cut_ratio)
        if new_bill_list == [] or payamount <= input.residual:
            schema = {
                'payment_order_id': payment_blob['id'],
                'payamount': payamount,
                'leftpayamount': payamount,
                'billids': []
            }
        else:

            st = db.db_process_v2(new_bill_list, int(payamount_def), int(input.residual), True, iis, 0)
            if (not is_best) and iis-st.amount_sum >= input.residual:
                schema = {
                    'payment_order_id': payment_blob['id'],
                    'payamount': payamount,
                    'leftpayamount': payamount,
                    'billids': []
                }
            else:
                schema = {
                    'payment_order_id': payment_blob['id'],
                    'payamount': payamount,
                    'leftpayamount': iis - st.amount_sum,
                    'billids': [p.id for p in st.detail] + [pp['id'] for pp in step1_bills]
                }
            for p in st.detail:
                used_set.add(p.id)
        schemas.append(schema)
    for tpl in schemas:
        if len(tpl['billVos']) > 0:
            complete_num += 1
    t2 = time.time()
    return {'success': 1, 'schemes': schemas, 'total_time': t2 - t1, 'completed_num': complete_num}



@base_router.post('/bill_AI_v3', description='单次配票模式')
async def bill_ai_v3(input: SingleBillV3):
    json_data = jsonable_encoder(input)
    save_path = os.path.join(DEBUG_DIR, '{}.json'.format(input.batchNo))
    json.dump(json_data, open(save_path, 'w'))
    print('sortmode___{}, payment____{}, bill_Bum____{}'.format(input.sortmode, input.payamount, len(input.bills)))
    t1 = time.time()
    ### 判断最高优先级是哪个 ###
    sortrules = input.sortRules
    filter_instance = ''
    num_day = 200
    for sortrule_i in sortrules:
        sortlevel = sortrule_i['sortLevel']
        pro_key = sortrule_i['propertiesKey']
        pro_value = sortrule_i['propertiesValue']
        if sortlevel == 1:
            if pro_key == '2':
                filter_instance = 'time'
                num_day = int(pro_value)
            if pro_key == '3':
                filter_instance = 'org'

            if pro_key == '6':
                filter_instance = 'accept'

    res, is_success = db_utils.main_match_v3(input, filter_instance, num_day, sortrules)

    if not is_success:
        res, is_success = db_utils.main_match_v3(input, '', num_day, sortrules)
    t2 = time.time()
    return {
        'success': int(is_success), 'schemes': res, 'total_time': t2-t1
    }



@base_router.post('/bill_AI_batch_v3', description='单次配票模式')
async def bill_ai_batch_v3(input: BatchBillV3):
    json_data = jsonable_encoder(input)
    save_path = os.path.join(DEBUG_DIR, '{}.json'.format(input.batchNo))
    json.dump(json_data, open(save_path, 'w'))
    t1 = time.time()
    ### 判断最高优先级是哪个 ###
    back_path_list = input.backPath
    payment_order_list = input.payment_order_list
    all_bill_map = {}
    for single_pay_blob in payment_order_list:
        for bill in single_pay_blob['bills']:
            if not bill['id'] in all_bill_map:
                all_bill_map[bill['id']] = bill
    schemas_all = []
    sortrules = input.sortRules
    filter_instance = ''
    num_day = 200
    used_set = set()
    for sortrule_i in sortrules:
        sortlevel = sortrule_i['sortLevel']
        pro_key = sortrule_i['propertiesKey']
        pro_value = sortrule_i['propertiesValue']
        if sortlevel == 1:
            if pro_key == '2':
                filter_instance = 'time'
                num_day = int(pro_value)
            if pro_key == '3':
                filter_instance = 'org'

            if pro_key == '5':
                filter_instance = 'bill_type'

            if pro_key == '6':
                filter_instance = 'accept'

            if pro_key == '4':
                filter_instance = 'money_type'
    un_success_num = 0
    complete_num = 0
    for k, payment_blob in enumerate(payment_order_list):
        if un_success_num >= 2:
            res, is_success = db_utils.main_match_batch_single_v3(input, payment_blob, filter_instance, num_day, sortrules, used_set, all_bill_map, back_path_list, is_force_delete=False)
        else:
            res, is_success = db_utils.main_match_batch_single_v3(input, payment_blob, filter_instance, num_day, sortrules, used_set, all_bill_map, back_path_list, is_force_delete=True)
            if is_success == False:
                un_success_num += 1
                #todo 尽管这边需要把全部加进来，但是排序还是要排的
                res, is_success = db_utils.main_match_batch_single_v3(input, payment_blob, filter_instance, num_day, sortrules,
                                                                      used_set, all_bill_map, back_path_list, is_force_delete=False)


        if is_success:
            complete_num += 1
        for bill in res['billVos']:
            bill['useAmount'] = round(bill['useAmount'], 2)
        # res['']
        schemas_all.append(res)

    t2 = time.time()

    save_path = os.path.join(DEBUG_DIR, 'res_{}.json'.format(input.batchNo))
    res = {
        'success': 1, 'schemes': schemas_all, 'total_time': t2-t1, 'completed_num': complete_num
    }
    json.dump(res, open(save_path, 'w'))
    return res



