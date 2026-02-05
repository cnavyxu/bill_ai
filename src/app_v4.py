# -- coding: utf-8 --
# @time :
# @author : weidong
# @email : jiangwd1598@fingard.com
# @software: pycharm
from fastapi import FastAPI, Request, UploadFile, File, BackgroundTasks, Depends
from fastapi.encoders import jsonable_encoder
from schema import SingleBill, BatchBill, BatchBillNew, SingleBillV2, BatchBillNewV2, SingleBillDiscount, SingleBillV3, \
    BatchBillV3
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
import dl_function
import copy
DEBUG_DIR = '../fei'
if not os.path.exists(DEBUG_DIR):
    os.mkdir(DEBUG_DIR)

base_router_v4 = APIRouter()


def define_payamount(payamount, com_max, residual=0):
    if residual <= 1:
        if payamount < com_max:
            return payamount, 1.0
        else:
            return com_max, payamount / com_max
    else:
        tmp = int(conf.SPAN_RATIO * payamount / residual)
        if tmp >= com_max:
            return com_max, payamount / com_max

        elif tmp < conf.F_NUM_MIN:
            cels = min(payamount, conf.F_NUM_MIN)
            return cels, payamount / cels

        else:
            return tmp, payamount / tmp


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
        ratio = pay_max / com_max

    for pay_ord_blob in pay_ord_list:
        pay_map_raw[pay_ord_blob['id']] = pay_ord_blob['amount']
        pay_map[pay_ord_blob['id']] = pay_ord_blob['amount'] / ratio

    return min(com_max, pay_max), ratio, pay_map, pay_map_raw


def succeed_2000_process(bills, max_residul, payment):
    if len(bills) <= 2000 and payment <= conf.MAX_RESIDULE // 2:
        return [], bills, 0
    bill_len = len(bills)
    if bill_len == 0:
        return [], [], 0
    sorted_bill = sorted(bills, key=lambda k: k['amount'])
    media_amount = sorted_bill[int(bill_len / 3)]['amount'] + sorted_bill[int(bill_len * 2 / 3)]['amount']

    max_residul_shift = min(max_residul, media_amount * conf.FILTER_LEFT_NUM)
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
    return res, new_bills, sum_payment  # 选中的bill 剩下的bill 选中的金额总计


def succeed_2000_process_v2(bills, max_residul, payment):
    if len(bills) <= 2000 and payment <= conf.MAX_RESIDULE // 2:
        return [], bills, 0
    bill_len = len(bills)
    if bill_len == 0:
        return [], [], 0
    sorted_bill = sorted(bills, key=lambda k: k['usableAmount'])
    media_amount = sorted_bill[int(bill_len / 3)]['usableAmount'] + sorted_bill[int(bill_len * 2 / 3)]['usableAmount']

    max_residul_shift = min(max_residul, media_amount * conf.FILTER_LEFT_NUM)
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
        cut_amount_i = bill['amount'] / cut_ratio
        cut_num += cut_amount_i - int(cut_amount_i)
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
    # 输入start 为 整数, end 为整数, use_amount 为浮点数
    if start is None or end is None:
        return (start, end)
    else:
        dd = int(use_amount * 100)
        start = start + dd

    return (start, end)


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




def filter_zuzhi(pay_blob, back_list, is_pulsive, last_step_bill = [], sortrules = [], is_first = True):
    most_key = '8'
    time_v = None
    for blob in sortrules:
        if blob['sortLevel'] == 1:
            most_key = blob['propertiesKey']
            time_v = blob['propertiesValue']
    if most_key == '3':
        if back_list == []:
            ddp = pay_blob['bills']
            res = []
            for dp in ddp:
                if dp['id'] in last_step_bill:
                    continue
                else:
                   res.append(dp)
            ccp = copy.deepcopy(pay_blob)
            ccp['bills'] = res
            return ccp
        res = copy.deepcopy(pay_blob)
        bills = res['bills']
        new_bills = []
        for bill in bills:
            if bill['id'] in last_step_bill:
                continue
            if is_pulsive == '1':
                if bill['orgId'] in back_list:
                    new_bills.append(bill)
            else:
                new_bills.append(bill)
        res['bills'] = new_bills
        return res

    if most_key == '2':
        res = copy.deepcopy(pay_blob)
        new_bills = []
        bills = res['bills']
        for bill in bills:
            if bill['id'] in last_step_bill:
                continue
            if is_pulsive == '1' and is_first:
                ppl = time_v.split('-')
                is_big, time_day = ppl[0], ppl[1]
                if is_big == '1':
                    if bill['endDays'] > int(time_day):
                        new_bills.append(bill)
                else:
                    if bill['endDays'] < int(time_day):
                        new_bills.append(bill)
            else:
                new_bills.append(bill)

        res['bills'] = new_bills
        return res

    else:
        ccp = copy.deepcopy(pay_blob)
        return ccp






def get_bb_used(bills, payment, used_set):
    res = []
    tmp_pay = 0
    for bill in bills:
        if bill['id'] in used_set:
            continue
        if tmp_pay + bill['usableAmount'] < payment + 0.0001:
            tmp_pay += bill['usableAmount']
            res.append(bill)

    return res, round(tmp_pay, 2)



def wrap_sortlevel(input):
    sorRules = input.sortRules
    sorRules = sorted(sorRules, key=lambda a: a['weight'], reverse=True)
    for i, pp_blob in enumerate(sorRules):
        pp_blob['sortLevel'] = i+1
    input.sortRules = sorRules



@base_router_v4.post('/bill_AI_batch', description='单次配票模式')
def bill_ai_batch(input: BatchBillV3):
    wrap_sortlevel(input)
    json_data = jsonable_encoder(input)
    save_path = os.path.join(DEBUG_DIR, '{}.json'.format(input.batchNo))
    # j_str = json.dumps(json_data)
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
    used_set = set()
    complete_num = 0

    is_back_path = False
    back_sort_value = None
    for sort_blob in sortrules:
        propertiesKey = int(sort_blob['propertiesKey'])

        if propertiesKey == 3:
            propertiesValue = int(sort_blob['propertiesValue'])
            back_sort_value = propertiesValue
            if propertiesValue == 2:
                is_back_path = True

    # input.isEqualsPayAmount = '0'
    for payment_blob in payment_order_list:
        if not 'tradePath' in payment_blob:
            payment_blob['tradePath'] = []

        if not 'mergePath' in payment_blob:
            payment_blob['mergePath'] = []
        dd1 = payment_blob['tradePath']
        dd2 = payment_blob['mergePath']

        if back_sort_value is None:
            pass
        else:
            if back_sort_value == 3:
                cc1 = dd1 + dd2
                payment_blob['tradePath'] = cc1
                payment_blob['mergePath'] = []

            if back_sort_value == 2:
                payment_blob['mergePath'] = []


    if input.isEqualsPayAmount == '1':
        res_payment_order_list = []
        for payment_blob in payment_order_list:

            tp_bills = []
            for bill in payment_blob['bills']:
                if -conf.EPS < bill['usableAmount'] - payment_blob['amount'] < conf.EPS:
                    if not bill['id'] in used_set:
                        tp_bills.append(bill)

            #这一步好像是不需要任何强制过滤的 #todo
            if 'tradePath' in payment_blob and 'mergePath' in payment_blob:
                tmp_back_path_list = payment_blob['tradePath'] + payment_blob['mergePath']
            else:
                tmp_back_path_list = back_path_list
            if tp_bills == []:
                res_payment_order_list.append(payment_blob)
            else:
                db_utils.fuyu_sort_num_v2(tp_bills, is_back_path, payment_blob['orgId'], tmp_back_path_list, sort_level_blob = input.sortRules, payment=payment_blob['amount'])
                tp_bills = sorted(tp_bills, key=lambda a: a['fu_num'])
                choice_bill = tp_bills[-1]
                used_set.add(choice_bill['id'])
                tmp_re_bill = {'id': choice_bill['id'], 'useAmount': round(choice_bill['usableAmount'], 2), 'childBillFrom': None,
               'childBillTo': None}


                res_schemes = {
                    'payment_order_id': payment_blob['id'],
                    'payamount': round(payment_blob['amount'], 2),
                    'leftpayamount': 0,
                    'billVos': [tmp_re_bill],
                    'residual': round(input.residual, 2),
                    'minSplitAmount': input.minSplitAmount
                }

                complete_num += 1
                schemas_all.append(res_schemes)

    else:
        res_payment_order_list = payment_order_list

    for k, payment_blob in enumerate(res_payment_order_list):


        payment_blob_copy = filter_zuzhi(payment_blob, [payment_blob['orgId']], input.isHighWeightFillBill, sortrules=input.sortRules, is_first=True)   ##过滤票据


        tmp_back_path_list_step1 = [payment_blob['orgId']]


        if input.splitBillFavorite == '1':
            res, is_success = dl_function.main_match_batch_single_v3_no_split(input, payment_blob_copy, sortrules,   #这里如果success默认会更新used_set all_bill_map
                                                                  used_set, all_bill_map, tmp_back_path_list_step1)



        elif input.splitBillFavorite == '3':
            res, is_success = dl_function.main_match_batch_single_v3_split(input, payment_blob_copy, sortrules,
                                                                           used_set, all_bill_map, tmp_back_path_list_step1)


        else:
            res, is_success = dl_function.main_match_batch_single_v3_merge(input, payment_blob_copy, sortrules,
                                                                        used_set, all_bill_map, tmp_back_path_list_step1)


        if is_success == True:
            pass
        else:
            sp_bills = copy.deepcopy(payment_blob_copy['bills'])
            db_utils.fuyu_sort_num_v2(sp_bills, is_back_path, payment_blob_copy['orgId'], tmp_back_path_list_step1, input.sortRules, payment_blob_copy['amount'])
            sorted(sp_bills, key=lambda a: a['fu_num'], reverse=True)
            step1_res_bills, step1_payment = get_bb_used(sp_bills, payment_blob_copy['amount'], used_set)   #todo 这边要求最小金额
            exclude_bill_step1 = [bill['id'] for bill in step1_res_bills]
            tmp_back_path_list = payment_blob['tradePath']
            payment_blob_copy = filter_zuzhi(payment_blob, tmp_back_path_list, input.isHighWeightFillBill, exclude_bill_step1, sortrules=input.sortRules, is_first=False)


            payment_blob_copy['amount'] = payment_blob_copy['amount'] - step1_payment
            tmp_back_path_list_step2 = payment_blob['tradePath']


            if input.splitBillFavorite == '1':
                res, is_success = dl_function.main_match_batch_single_v3_no_split(input, payment_blob_copy, sortrules,    #这边的结果需要加上原来的step1_payment
                                                                                  used_set, all_bill_map,
                                                                                  tmp_back_path_list_step2)


            elif input.splitBillFavorite == '3':
                res, is_success = dl_function.main_match_batch_single_v3_split(input, payment_blob_copy, sortrules,
                                                                               used_set, all_bill_map,
                                                                               tmp_back_path_list_step2)

                                          
            else:
                res, is_success = dl_function.main_match_batch_single_v3_merge(input, payment_blob_copy, sortrules,
                                                                               used_set, all_bill_map,
                                                                               tmp_back_path_list_step2)



            if is_success==True:
                res['payamount'] = payment_blob['amount']
                for bill_j in step1_res_bills:
                    tmp = {'id': bill_j['id'], 'useAmount': bill_j['usableAmount'], 'childBillFrom': None,
                       'childBillTo': None}
                    res['billVos'].append(tmp)
                db_utils.update_map_all(step1_res_bills, all_bill_map, used_set, input.isPreresolution)
            else:
                sp_bills = copy.deepcopy(payment_blob_copy['bills'])
                db_utils.fuyu_sort_num_v2(sp_bills, is_back_path, payment_blob_copy['orgId'],
                                          tmp_back_path_list_step2, input.sortRules, payment_blob_copy['amount'])
                sorted(sp_bills, key=lambda a: a['fu_num'], reverse=True)
                step2_res_bills, step2_payment = get_bb_used(sp_bills, payment_blob_copy['amount'], used_set)
                # db_utils.update_map_all(step2_res_bills, all_bill_map, used_set, input.isPreresolution)
                exclude_bill_step2 = [bill['id'] for bill in step2_res_bills] + exclude_bill_step1
                payment_blob_copy = filter_zuzhi(payment_blob, [], input.isHighWeightFillBill, exclude_bill_step2, sortrules=input.sortRules, is_first=False)

                payment_blob_copy['amount'] = payment_blob_copy['amount'] - step1_payment - step2_payment

                if 'tradePath' in payment_blob and 'mergePath' in payment_blob:
                    tmp_back_path_list = payment_blob['tradePath'] + payment_blob['mergePath']
                else:
                    tmp_back_path_list = back_path_list




                if input.splitBillFavorite == '1':
                    res, is_success = dl_function.main_match_batch_single_v3_no_split(input, payment_blob_copy,
                                                                                      sortrules,
                                                                                      used_set, all_bill_map,
                                                                                      tmp_back_path_list)


                elif input.splitBillFavorite == '3':
                    res, is_success = dl_function.main_match_batch_single_v3_split(input, payment_blob_copy, sortrules,
                                                                                   used_set, all_bill_map,
                                                                                   tmp_back_path_list)


                else:
                    res, is_success = dl_function.main_match_batch_single_v3_merge(input, payment_blob_copy, sortrules,
                                                                                   used_set, all_bill_map,
                                                                                   tmp_back_path_list)



                if is_success:
                    res['payamount'] = payment_blob['amount']
                    for bill_j in step1_res_bills:
                        tmp = {'id': bill_j['id'], 'useAmount': bill_j['usableAmount'], 'childBillFrom': None,
                               'childBillTo': None}
                        res['billVos'].append(tmp)
                    for bill_j in step2_res_bills:
                        tmp = {'id': bill_j['id'], 'useAmount': bill_j['usableAmount'], 'childBillFrom': None,
                               'childBillTo': None}
                        res['billVos'].append(tmp)
                    db_utils.update_map_all(step1_res_bills, all_bill_map, used_set, input.isPreresolution)
                    db_utils.update_map_all(step2_res_bills, all_bill_map, used_set, input.isPreresolution)
        if is_success:
            complete_num += 1
            for bill in res['billVos']:
                bill['useAmount'] = round(bill['useAmount'], 2)
        # res['']
            schemas_all.append(res)
        else:
            tmp_back_path_list = payment_blob['tradePath'] + payment_blob['mergePath']
            if input.splitBillFavorite == '1':
                res, is_success = dl_function.main_match_batch_single_v3_no_split(input, payment_blob,
                                                                                  sortrules,
                                                                                  used_set, all_bill_map,
                                                                                  tmp_back_path_list)





            elif input.splitBillFavorite == '3':
                res, is_success = dl_function.main_match_batch_single_v3_split(input, payment_blob, sortrules,
                                                                               used_set, all_bill_map,
                                                                               tmp_back_path_list)


            else:
                res, is_success = dl_function.main_match_batch_single_v3_merge(input, payment_blob, sortrules,
                                                                               used_set, all_bill_map,
                                                                               tmp_back_path_list)

            if is_success:
                complete_num += 1
                for bill in res['billVos']:
                    bill['useAmount'] = round(bill['useAmount'], 2)
                # res['']
            schemas_all.append(res)


    t2 = time.time()

    save_path = os.path.join(DEBUG_DIR, 'res_{}.json'.format(input.batchNo))

    if complete_num == 0 and len(schemas_all) == 0:
        res = {
            'success': 0, 'schemes': schemas_all, 'total_time': t2 - t1, 'completed_num': complete_num
        }
    else:
        res = {
            'success': 1, 'schemes': schemas_all, 'total_time': t2 - t1, 'completed_num': complete_num
        }





    json.dump(res, open(save_path, 'w'))
    return res







@base_router_v4.post('/bill_AI', description='单次配票模式')
async def bill_ai(input: SingleBillV3):
    json_data = jsonable_encoder(input)
    save_path = os.path.join(DEBUG_DIR, '{}.json'.format(input.batchNo))
    json.dump(json_data, open(save_path, 'w'))
    t1 = time.time()
    ### 判断最高优先级是哪个 ###
    back_path_list = input.backPath
    all_bill_map = {}
    sortrules = input.sortRules
    used_set = set()

    payment_blob = {
        'amount': input.payamount,
        'orgName': input.orgName,
        'orgId': input.orgId,
        'bills': input.bills,
        'id': input.payment_order_id
    }

    all_bill_map = {}

    for bill in input.bills:
        if not bill['id'] in all_bill_map:
            all_bill_map[bill['id']] = bill

    if hasattr(payment_blob, 'tradePath'):
        payment_blob_copy = filter_zuzhi(payment_blob, payment_blob.tradePath, input.isHighWeightFillBill)
    else:
        payment_blob_copy = copy.deepcopy(payment_blob)
    if hasattr(payment_blob, 'tradePath'):
        tmp_back_path_list = payment_blob.tradePath
    else:
        tmp_back_path_list = back_path_list
    if input.splitBillFavorite == '1':
        res, is_success = dl_function.main_match_batch_single_v3_no_split(input, payment_blob_copy, sortrules,
                                                                          used_set, all_bill_map, tmp_back_path_list)


    elif input.splitBillFavorite == '3':
        res, is_success = dl_function.main_match_batch_single_v3_split(input, payment_blob_copy, sortrules,
                                                                       used_set, all_bill_map, tmp_back_path_list)


    else:
        res, is_success = dl_function.main_match_batch_single_v3_merge(input, payment_blob_copy, sortrules,
                                                                       used_set, all_bill_map, tmp_back_path_list)

    if is_success == True:
        pass
    else:
        if hasattr(payment_blob, 'tradePath') and hasattr(payment_blob, 'mergePath'):
            tmp_back_path_list = payment_blob.tradePath + payment_blob.mergePath
            payment_blob_copy = filter_zuzhi(payment_blob, tmp_back_path_list, input.isHighWeightFillBill)
        else:
            payment_blob_copy = copy.deepcopy(payment_blob)
        if hasattr(payment_blob, 'tradePath') and hasattr(payment_blob, 'mergePath'):
            tmp_back_path_list = payment_blob.tradePath + payment_blob.mergePath
        else:
            tmp_back_path_list = back_path_list

        if input.splitBillFavorite == '1':
            res, is_success = dl_function.main_match_batch_single_v3_no_split(input, payment_blob_copy, sortrules,
                                                                              used_set, all_bill_map,
                                                                              tmp_back_path_list)


        elif input.splitBillFavorite == '3':
            res, is_success = dl_function.main_match_batch_single_v3_split(input, payment_blob_copy, sortrules,
                                                                           used_set, all_bill_map,
                                                                           tmp_back_path_list)


        else:
            res, is_success = dl_function.main_match_batch_single_v3_merge(input, payment_blob_copy, sortrules,
                                                                           used_set, all_bill_map,
                                                                           tmp_back_path_list)

        if is_success == True:
            pass
        else:
            if hasattr(payment_blob, 'tradePath') and hasattr(payment_blob, 'mergePath'):
                tmp_back_path_list = payment_blob.tradePath + payment_blob.mergePath
            else:
                tmp_back_path_list = back_path_list

            if input.splitBillFavorite == '1':
                res, is_success = dl_function.main_match_batch_single_v3_no_split(input, payment_blob,
                                                                                  sortrules,
                                                                                  used_set, all_bill_map,
                                                                                  tmp_back_path_list)


            elif input.splitBillFavorite == '3':
                res, is_success = dl_function.main_match_batch_single_v3_split(input, payment_blob, sortrules,
                                                                               used_set, all_bill_map,
                                                                               tmp_back_path_list)


            else:
                res, is_success = dl_function.main_match_batch_single_v3_merge(input, payment_blob, sortrules,
                                                                               used_set, all_bill_map,
                                                                               tmp_back_path_list)


    t2 = time.time()

    save_path = os.path.join(DEBUG_DIR, 'res_{}.json'.format(input.batchNo))
    res = {
        'success': int(is_success), 'schemes': res, 'total_time': t2 - t1
    }
    json.dump(res, open(save_path, 'w'))
    return res
