from fastapi import FastAPI, Request, UploadFile, File, BackgroundTasks, Depends
from fastapi.encoders import jsonable_encoder
from schema import SingleBill, BatchBill, BatchBillNew, SingleBillV2, BatchBillNewV2, SingleBillDiscount, SingleBillV3, BatchBillV3
import math
import random
import conf
import time
import json
import gc
import os
import db
import db_utils
from conf import EPS
from fastapi import APIRouter
longji_router = APIRouter()
DEBUG_DIR = '../fei'




def set_filter_bill(bill_list, used_set):
    res = []
    for bill in bill_list:
        if bill['id'] in used_set:
            continue
        res.append(bill)
    return res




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




def succeed_2000_process_v2(bills, max_residul, payment, candi_used):
    new_bills = []
    for bill in bills:
        if bill['id'] in candi_used:
            continue
        else:
            new_bills.append(bill)
    bills = new_bills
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
        if  bill['id'] in candi_used:
            continue
        if sum_payment + bill['usableAmount'] < payment - max_residul_shift:
            res.append(bill)
            sum_payment += bill['usableAmount']
        else:
            for t in bills[i:]:
                new_bills.append(t)
            break
    return res, new_bills, sum_payment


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



def resort(left_bill_split, leftpay):
    small_list = []
    big_list = []
    for bill in left_bill_split:
        amount = bill['usableAmount']
        if amount <= leftpay:
            small_list.append(bill)
        else:
            big_list.append(bill)
    res = []
    small_list = sorted(small_list, key=lambda a: a['usableAmount'], reverse=True)
    big_list = sorted(big_list, key=lambda a:a['usableAmount'])
    res.extend(small_list)
    res.extend(big_list)
    return res, len(small_list), len(big_list)

def resort_sencond(sort_bills, i_ind, small_ind):
    res = []
    t1 = sort_bills[0:i_ind]
    if i_ind<=small_ind:
        t2 = sort_bills[i_ind:small_ind]
        t3 = sort_bills[small_ind:]
    else:
        t2 = []
        t3 = sort_bills[small_ind:]
    res.extend(t1)
    res.extend(t2)
    res.extend(t3)
    return res


def wrap_bill_ai_v2_res(schemes_step2, bills_map, left_bill_split, step1_res_bills, minSplitAmount, residual, payment, is_best=False, candi_used=None):
    #这边约定票据用完了就赋值None
    res = schemes_step2
    res_bills = []
    leftpayamount = schemes_step2['leftpayamount']
    left_bill_split, small_len, _ = resort(left_bill_split, leftpayamount)
    # for bill in step1_res_bills:
    #     tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None, 'childBillTo': None}
    #     res_bills.append(tmp)
    # for bill_ss in schemes_step2['billids']:
    #     bill_id = bill_ss
    #     ch_bill = bills_map[bill_id]
    #     tmp = {'id': ch_bill['id'], 'useAmount': ch_bill['usableAmount'], 'childBillFrom': None, 'childBillTo': None}
    #     res_bills.append(tmp)
    res.pop('billids')
    # sorted_left_bill_split = sorted(left_bill_split, key=lambda k: k['usableAmount'])
    for bill_id in candi_used:
        tmp = {'id': bill_id, 'useAmount': bills_map[bill_id]['amount'], 'childBillFrom': None,
               'childBillTo': None}
        res_bills.append(tmp)
    # for bill in sorted_left_bill_split:
    for i in range(len(left_bill_split)):
        bill = left_bill_split[i]
        if i == 3:
            resort_sencond(left_bill_split, i, small_len)
        if leftpayamount <= EPS:
            break
        # if not is_best:
        #     if leftpayamount <= residual:
        #         break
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

    is_best = False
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



def is_success(schema, is_best, residual):
    if not is_best:
        if schema['leftpayamount'] > residual + 0.01:
            return False
    return True


def two_sum_sample(bills, leftpay):
    bills = sorted(bills, key=lambda a: a['usableAmount'])
    start_ind = 0
    end_ind = len(bills)-1
    res = None
    while(end_ind>start_ind):
        big_amount = bills[end_ind]['usableAmount']
        small_amount = bills[start_ind]['usableAmount']
        if leftpay-EPS <=big_amount + small_amount <= leftpay+EPS:
            res = [bills[end_ind], bills[start_ind]]
            break
        if big_amount + small_amount+EPS < leftpay:
            start_ind += 1
        else:
            end_ind -= 1
    return res





@longji_router.post('/bill_AI_batch_new_v2', description='新的批量票据处理接口')
async def bill_ai_batch_new_v2(input: BatchBillNewV2):
    json_data = jsonable_encoder(input)
    save_path = os.path.join(DEBUG_DIR, '{}.json'.format(input.batchNo))
    json.dump(json_data, open(save_path, 'w'))
    payment_order_list = input.payment_order_list
    print(input.sortmode)
    print(input.residual)
    # print(input.payment_order_list)
    used_set = set()
    schemas_all = []
    complete_num = 0
    print('sortmode___{}, payment_len____{}'.format(input.sortmode, len(input.payment_order_list)))
    t1 = time.time()
    new_payment_order_list = []
    pay_blob_have = []
    pay_blob_have_not = []
    for payment_blob in payment_order_list:
        is_have = False
        payamount = payment_blob['amount']
        for bill in payment_blob['bills']:
            if payamount - conf.EPS < bill['usableAmount'] < payamount + conf.EPS:
                is_have = True
                break
        if is_have == True:
            pay_blob_have.append(payment_blob)
        else:
            pay_blob_have_not.append(payment_blob)
    new_payment_order_list.extend(pay_blob_have)
    new_payment_order_list.extend(pay_blob_have_not)
    payment_order_list = new_payment_order_list
    for k, payment_blob in enumerate(payment_order_list):
        payamount = payment_blob['amount']
        # input.residual = int(payamount/5)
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
        bills_map = {}
        for bill in tmp_all:
            bills_map[bill['id']] = bill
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
        if schemes_step2['leftpayamount'] < conf.EPS:
            schemas_all.append(schemes_step2)
            continue
        two_sum_res = two_sum_sample(tmp_all, payamount)
        if two_sum_res is None:
            pass
        else:
            schemes_step2 = {
                'payment_order_id': payment_blob['id'],
                'payamount': payamount,
                'leftpayamount': 0,
                'billVos': [],
                'residual': input.residual,
                'minSplitAmount': input.minSplitAmount
            }
            tmp0 = {'id': two_sum_res[0]['id'], 'useAmount': two_sum_res[0]['usableAmount'], 'childBillFrom': None,
                   'childBillTo': None}
            tmp1 = {'id': two_sum_res[1]['id'], 'useAmount': two_sum_res[1]['usableAmount'], 'childBillFrom': None,
                   'childBillTo': None}

            schemes_step2['billVos'].append(tmp0)
            schemes_step2['billVos'].append(tmp1)
            schemes_step2['leftpayamount'] = 0
            used_set.add(two_sum_res[0]['id'])
            used_set.add(two_sum_res[1]['id'])
            schemas_all.append(schemes_step2)
            continue

        candi_used = []
        tmp_filter_big = sorted(tmp_all, key=lambda a: a['amount'], reverse=True)
        iis = payamount
        for bill in tmp_filter_big:
            # if bill['amount'] < payamount/10:
            if bill['amount'] < payamount / 10 and iis < bill['amount']:
                break
            if bill['amount'] <= iis + EPS:
                iis = iis - bill['amount']
                # tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None,
                #        'childBillTo': None}
                candi_used.append(bill['id'])
                schemes_step2['leftpayamount'] = iis
                if iis <= payamount/10:
                    break
            else:
                continue




        step1_bills_no_split, left_bills_old, step1_payment = succeed_2000_process_v2(res_old_bills, conf.MAX_RESIDULE // 2, iis, candi_used)
        iis = iis - step1_payment

        for t in step1_bills_no_split:
            candi_used.append(t['id'])

        # candi_used.extend(step1_bills_no_split)

        step1_bills_new, left_bills_new, step2_payment = succeed_2000_process_v2(res_new_bills,
                                                                                 conf.MAX_RESIDULE // 2,
                                                                                    iis, candi_used)
        iis = iis - step2_payment

        for t in step1_bills_new:
            candi_used.append(t['id'])
        # candi_used.extend(step1_bills_new)

        step1_bills_split, left_bills_split, step3_payment = succeed_2000_process_v2(res_split_bills,
                                                                                     conf.MAX_RESIDULE // 2, iis, candi_used)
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


        id2amount_map, new_bill_list, is_best = wrap_bills_v2_fenduan(left_bills_all, input.sortmode, cut_ratio, '0')
        step1_res_bills = [pp for pp in step1_bills_no_split] + [pp for pp in step1_bills_new] + [pp for pp in
                                                                                                  step1_bills_split]
        if len(new_bill_list) == 0:
            schemes_step2 = {
                'payment_order_id': payment_blob['id'],
                'payamount': payamount,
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
            st = db.db_process_v2(new_bill_list, int(payamount_def), max(int(resl), int(iis/4)), False, iis, int(0))
            # fw = open('/mnt/e/项目/配票/测试日志/debug/aa2.txt', 'w')
            # for j_bill in new_bill_list:
            #     j_tmp = '{}\t{}\t{}\n'.format(j_bill.id, j_bill.amount, j_bill.raw_amount)
            #     fw.write(j_tmp)
            # fw.flush()
            schemes_step2 = {                'payment_order_id': payment_blob['id'],
                'payamount': payamount,
                'leftpayamount': iis - st.amount_sum,
                'billids': [],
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
                                  input.residual, payamount, is_best, candi_used=candi_used)



        at = is_success(schemes_step2, False, input.residual)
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




@longji_router.post('/bill_AI_v2', description='单次配票模式')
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

    schemes_step2 = {
        'payment_order_id': '',
        'payamount': payamount,
        'leftpayamount': payamount,
        'billVos': [],
        'residual': input.residual,
        'minSplitAmount': input.minSplitAmount
    }
    candi_used = []


    tmp_filter_big = sorted(tmp_all, key=lambda a: a['amount'], reverse=True)
    iis = payamount
    for bill in tmp_filter_big:
        if bill['amount'] < payamount / 10:
            break
        if bill['amount'] < iis:
            iis = iis - bill['amount']
            # tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None,
            #        'childBillTo': None}
            candi_used.append(bill['id'])
            schemes_step2['leftpayamount'] = payamount
            if iis <= payamount / 10:
                break
        else:
            continue





    step1_bills_no_split, left_bills_old, step1_payment = succeed_2000_process_v2(res_old_bills, conf.MAX_RESIDULE//2, iis, candi_used)
    iis =iis - step1_payment
    for t in step1_bills_no_split:
        candi_used.append(t['id'])
    step1_bills_new, left_bills_new, step2_payment = succeed_2000_process_v2(res_new_bills,
                                                                                       conf.MAX_RESIDULE // 2,
                                                                                       iis, candi_used)
    iis = iis - step2_payment
    for t in step1_bills_new:
        candi_used.append(t['id'])
    step1_bills_split, left_bills_split, step3_payment = succeed_2000_process_v2(res_split_bills, conf.MAX_RESIDULE//2, iis, candi_used)
    iis = iis - step3_payment


    for t in step1_bills_split:
        candi_used.append(t['id'])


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
        for ij_bill in st.detail:
            candi_used.append(ij_bill.id)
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
            candi_used.append(tt['id'])
        else:
            break
    schemes_step2['leftpayamount'] = leftpayamount


    res = wrap_bill_ai_v2_res(schemes_step2, bills_map, left_bills_split, step1_res_bills, input.minSplitAmount, input.residual, payamount, is_best, candi_used)

    at = is_success(schemes_step2, is_best, input.residual)
    res['leftpayamount'] = round(res['leftpayamount'], 2)
    billvos = res['billVos']
    for bill in billvos:
        bill['useAmount'] = round(bill['useAmount'], 2)

    return {'success': int(at),  'schemes': res}