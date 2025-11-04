import json
import time
import os
import db
import copy
import conf
import db_utils_weixing
import db_utils
import dl_function_weixing
from fastapi import APIRouter
from fastapi.encoders import jsonable_encoder
weixingshihua_router = APIRouter()
from schema import BatchBillV3
DEBUG_DIR = '../fei'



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


def filter_chengduiren(pay_blob, temp_chengdui_class, used_set, last_bill_all):
    tmp_in_set = set()
    for bill in last_bill_all:
        tmp_in_set.add(bill['id'])
    accept_map = {
        'CDCWGS03': 9,
        'CDCWGS02': 8,
        'CDCWGS01': 7,
        'CDYH05': 6,
        'CDYH04': 5,
        'CDYH03': 4,
        'CDYH02': 3,
        'CDYH01': 2,
        'ALL': 1,
        'unkown': 10,
    }
    temp_chengdui_level = accept_map[temp_chengdui_class]
    res = copy.deepcopy(pay_blob)
    bills = res['bills']
    new_bills = []
    for bill in bills:
        if bill['id'] in used_set or bill['id'] in tmp_in_set:
            continue

        accept_i = bill['acceptorType']
        if accept_i in accept_map:
            if accept_map[accept_i] >= temp_chengdui_level:
               new_bills.append(bill)
            else:
                continue
        else:
            continue
    res['bills'] = new_bills
    return res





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


def wrap_sortlevel(input):
    sorRules = input.sortRules
    sorRules = sorted(sorRules, key=lambda a: a['weight'], reverse=True)
    for i, pp_blob in enumerate(sorRules):
        pp_blob['sortLevel'] = i+1
    input.sortRules = sorRules








@weixingshihua_router.post('/bill_AI_batch', description='单次配票模式')
def bill_ai_batch(input: BatchBillV3):
    wrap_sortlevel(input)
    json_data = jsonable_encoder(input)
    save_path = os.path.join(DEBUG_DIR, 'weixing_{}.json'.format(input.batchNo))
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

    res_payment_order_list = payment_order_list


    accept_map_reverse = {
        9: 'CDCWGS03',
        8: 'CDCWGS02',
        7: 'CDCWGS01',
        6: 'CDYH05',
        5: 'CDYH04',
        4: 'CDYH03',
        3: 'CDYH02',
        2: 'CDYH01',
        1: 'ALL',
        10: 'unkown',
    }
    accept_range = [10, 9, 8, 7, 6, 5, 4, 3, 2, 1]

    for k, payment_blob in enumerate(res_payment_order_list):
        is_all_success = False
        accept_set = set()
        for bill in payment_blob['bills']:
            accept_set.add(bill['acceptorType'])
        last_bills_all = []
        last_pay_num = payment_blob['amount']
        for accept_range_i in accept_range:
            accept_i = accept_map_reverse[accept_range_i]
            if not accept_i in accept_set:
                continue
            payment_blob_copy = filter_chengduiren(payment_blob, accept_i, used_set, last_bills_all)
            payment_blob_copy['amount'] = last_pay_num
            bills_copy = copy.deepcopy(payment_blob_copy['bills'])

            if len(bills_copy) == 0:
                continue

            db_utils.fuyu_sort_num_v2(bills_copy, is_back_path, payment_blob['orgId'], back_path_list, sort_level_blob=input.sortRules,
                             payment=payment_blob_copy['amount'])
            bills_copy = sorted(bills_copy, key=lambda a: a['fu_num'], reverse=True)
            tmp_one = None
            if accept_range_i > 1:
                if len(last_bills_all) > 0:
                    pass
                else:
                    for bill in bills_copy:
                        if bill['usableAmount'] <= payment_blob_copy['amount'] + conf.EPS:
                            # used_set.add(bill['id'])
                            tmp_one = {'id': bill['id'], 'useAmount': round(bill['usableAmount'], 2), 'childBillFrom': None, 'childBillTo': None}
                            if len(last_bills_all) < input.billCanSelectedNum-1:
                                last_bills_all.append(tmp_one)
                                new_bill_p = []
                                for bill_l in payment_blob_copy['bills']:
                                    if bill_l['id'] == bill['id']:
                                        continue
                                    else:
                                        new_bill_p.append(bill_l)
                                payment_blob_copy['bills'] = new_bill_p
                                break

            if not tmp_one is None:
                if abs(payment_blob_copy['amount'] - tmp_one['useAmount']) < conf.EPS:
                    payment_blob_copy['amount'] = 0
                else:
                    payment_blob_copy['amount'] = payment_blob_copy['amount'] - tmp_one['useAmount']
            else:
                pass
            if input.splitBillFavorite == '1':
                res, is_success = dl_function_weixing.main_match_batch_single_v3_no_split(input, payment_blob_copy, sortrules,
                                                                                  # 这里如果success默认会更新used_set all_bill_map
                                                                                  used_set, all_bill_map,
                                                                                  input.backPath)

            elif input.splitBillFavorite == '3':
                res, is_success = dl_function_weixing.main_match_batch_single_v3_split(input, payment_blob_copy, sortrules,
                                                                               used_set, all_bill_map,
                                                                               input.backPath, input.billCanSelectedNum-len(last_bills_all))

            else:
                res, is_success = dl_function_weixing.main_match_batch_single_v3_merge(input, payment_blob_copy, sortrules,
                                                                               used_set, all_bill_map,
                                                                               input.backPath)





            if is_success:
                is_all_success = True
                complete_num += 1
                res['payamount'] = payment_blob['amount']
                res['billVos'].extend(last_bills_all)
                schemas_all.append(res)
                for pp in last_bills_all:
                    used_set.add(pp['id'])
                break
            else:
                billvos = res['billVos']
                last_bills_all.extend(billvos)
                last_pay_num = res['leftpayamount']

        if is_all_success == False:
            schemes_step2 = {
                'payment_order_id': payment_blob['id'],
                'payamount': payment_blob['amount'],
                'leftpayamount': payment_blob['amount'],
                'billVos': [],
                'residual': input.residual,
                'minSplitAmount': input.minSplitAmount
            }
            schemas_all.append(schemes_step2)


    t2 = time.time()




    if complete_num == 0 and len(schemas_all)==0:
        res = {
            'success': 0, 'schemes': schemas_all, 'total_time': t2 - t1, 'completed_num': complete_num
        }
    else:
        res = {
            'success': 1, 'schemes': schemas_all, 'total_time': t2 - t1, 'completed_num': complete_num
        }
    # json.dump(res, open(save_path, 'w'))
    return res