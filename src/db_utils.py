import random
import conf
import math
import db
import copy
class TmpReturn(object):
    def __init__(self,):
        self.amount_sum = 0.0
        self.detail = []
        self.fu_number_sum = 0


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



def filter_time(bills, days):
    # expire_date = get_local_time_plus_n_days(days)
    res = []
    for bill in bills:
        if int(bill['endDays']) <= days:
            continue
        else:
            res.append(bill)
    return res



def filter_org(bills, orgid):
    res = []
    for bill in bills:
        if 'orgId' in bill:

            if bill['orgId'] == orgid:
                res.append(bill)
        else:
            res.append(bill)
    return res


def caculate_back_path_score(bill, back_path, score_ratio=3, org_name='', o_ratio=1):
    ##默认优先级高的在前面
    org_id = bill['orgId']
    id_sord_ind = -1
    if org_id == org_name:
        id_sord_ind = 15
    else:
        for i, back_path_i in enumerate(back_path[::-1]):
            if org_id == back_path_i:
                id_sord_ind = i
                break


    if id_sord_ind == -1:
        pass
    else:
        bill['fu_num'] += (1+(id_sord_ind+1)/2)*score_ratio*o_ratio


def caculate_back_path_score_v2(org_id, back_path, org_name=''):
    ##默认优先级高的在前面
    id_sord_ind = -1
    if org_id == org_name:
        return 1
    else:
        for i, back_path_i in enumerate(back_path[::-1]):
            if org_id == back_path_i:
                id_sord_ind = i
                break


    if id_sord_ind == -1:
        return 0
    else:
        return (1+id_sord_ind)/(len(back_path)+2)



def get_sort_ratio(sort_level_blob):
    kk_map = {
        '2': 'time',
        '3': 'org',
        '5': 'bill_type',
        '6': 'accept',
        '4': 'money_type'
    }
    res = {}
    tmp = []
    for tt in sort_level_blob:
        if tt['propertiesKey'] in ['2', '3', '5', '6', '4']:
            tmp.append(tt)
        else:
            pass

    tmp = sorted(tmp, key=lambda a: a['sortLevel'], reverse=True)
    for d, blob in enumerate(tmp):
        class_name = kk_map[blob['propertiesKey']]
        if not 'weight' in blob:
            res[class_name] = 1
        else:
            res[class_name] = blob['weight']
    if not 'time' in res:
        res['time'] = 0
    if not 'org' in res:
        res['org'] = 0
    if not 'accept' in res:
        res['accept'] = 0
    if not 'bill_type' in res:
        res['bill_type'] = 0
    if not 'money_type' in res:
        res['money_type'] = 0
    res['time'] = res['time']*2   #todo 临时解决
    return res


def fuyu_sort_num_v2(bills, is_back_path=False, org_name='', back_path=[], sort_level_blob =None, payment=None):

    for sort_blob_i in sort_level_blob:
        if sort_blob_i['propertiesKey'] == '4' and sort_blob_i['propertiesValue'] == '0':
            sort_blob_i['weight'] = 0

    accept_map = {
        'CDCWGS03': 9,
        'CDCWGS02': 8,
        'CDCWGS01': 7,
        'CDYH05': 6,
        'CDYH04': 5,
        'CDYH03': 4,
        'CDYH02': 3,
        'CDYH01': 2,
        'unkown': 10,
    }
    ratio_map = get_sort_ratio(sort_level_blob)
    max_days = 0

    for bill in bills:
        if 'endDays' in bill:
             if bill['endDays'] > max_days:
                 max_days = bill['endDays']
    #这步挺重要
    for bill in bills:
        bill['fu_num'] = 0






    is_time_set = False
    time_set_blob = None
    for key_blob in sort_level_blob:
        if key_blob['propertiesKey'] == '2':
            time_set_blob = key_blob['propertiesValue']
            is_time_set = True
            break





    ## 增加 到期期限评分
    if is_time_set:
        x_big_small, y_num_day, z_y_j = time_set_blob.split('-')
        for bill in bills:
            if x_big_small == '1':   #大于
                if bill['endDays'] >= int(y_num_day):
                    if z_y_j == '1':
                        bill['endDays_tmp'] = bill['endDays'] + 10 * max_days
                    else:
                        bill['endDays_tmp'] = 20*max_days - bill['endDays'] + 10 * max_days
                else:
                    if z_y_j == '1':
                        bill['endDays_tmp'] = bill['endDays']
                    else:
                        bill['endDays_tmp'] = max_days + 1 - bill['endDays']
            else:   #小于
                if bill['endDays'] >= int(y_num_day):
                    if z_y_j == '1':
                        bill['endDays_tmp'] = bill['endDays']
                    else:
                        bill['endDays_tmp'] = max_days + 1 - bill['endDays']
                else:
                    if z_y_j == '1':
                        bill['endDays_tmp'] = bill['endDays'] + 10 * max_days
                    else:
                        bill['endDays_tmp'] = 20 * max_days - bill['endDays'] + 10 * max_days

        for bill in bills:
            if 'endDays' in bill:
                tmp_l = (bill['endDays_tmp']) / (11 * max_days + 1)
                tmp_l = tmp_l * 0.5 + 0.5
                bill['fu_num'] = tmp_l * ratio_map['time']
            else:
                pass
    else:
        for bill in bills:
            if 'endDays' in bill:
                tmp_l = (bill['endDays'])/(11*max_days+1)
                tmp_l = tmp_l*0.5+0.5
                bill['fu_num'] = tmp_l*ratio_map['time']
            else:
                pass



    ## 增加 背书路径和组织的评分
    if ratio_map['org'] > 0:
        if is_back_path:
            for bill in bills:
                score_i = caculate_back_path_score_v2(bill['orgId'], back_path, org_name)
                bill['fu_num'] = (score_i*0.5 + 0.5) * ratio_map['org']
                # caculate_back_path_score(bill, back_path, 1, org_name, ratio_map['org'])

        else:
            for bill in bills:
                if bill['orgId'] == org_name:
                    bill['fu_num'] += 1*ratio_map['org']
                else:
                    pass
    ##承兑人 评分

    for bill in bills:
        if not 'acceptorType' in bill:
            continue
        if bill['acceptorType'] in accept_map:
            score_i = accept_map[bill['acceptorType']]/10
            bill['fu_num'] += ratio_map['accept'] * (0.5*score_i+0.5)
        else:
            pass
    #新老票据 评分


    for bill in bills:
        tmp_score = 1
        #优先级集约高，评分越大
        if bill.get('isSplit', '0') == '1':
            tmp_score = 0.3
        else:
            if bill.get('childBillFrom', None) is None and bill.get('childBillTo', None) is None:
                tmp_score = 0.9
            else:
                tmp_score = 0.5
        bill['fu_num'] += ratio_map['bill_type']*tmp_score



    money_mode = -1
    for level_blob_i in sort_level_blob:
        if level_blob_i['propertiesKey'] == '4':
            money_mode = int(level_blob_i['propertiesValue'])

    max_pay = 0
    for bill in bills:
        if bill['usableAmount'] > max_pay:
            max_pay = bill['usableAmount']

    if money_mode == 5:
        for bill in bills:
            tmp_fu = bill['usableAmount']/max_pay
            bill['fu_num'] += ratio_map['money_type']*(0.5*tmp_fu+0.5)


    if money_mode==11:
        for bill in bills:
            tmp_cut = bill['usableAmount'] - payment
            if -conf.EPS < tmp_cut < conf.EPS:
                tmp_cut = 0
            else:
                if tmp_cut > 0:
                    tmp_cut = abs(tmp_cut) - conf.EPS
                else:
                    tmp_cut = abs(tmp_cut) + conf.EPS
            bill['tmp_cut'] = tmp_cut
        sorted_bill = sorted(bills, key=lambda k: k['tmp_cut'], reverse=True)
        last_p = -100
        last_p_ind = -1
        tmp_dict = {}
        for bill in sorted_bill:
            if not bill['tmp_cut'] == last_p:
                last_p_ind += 1
                last_p = bill['tmp_cut']
            tmp_dict[bill['id']] = last_p_ind
        for bill in bills:
            if abs(bill['tmp_cut']) < 4 * conf.EPS:
                bill['fu_num'] += ratio_map['money_type']
                continue
            tmp_cut = bill['usableAmount'] - payment
            rank_id = tmp_dict[bill['id']]
            tmp_score = 0.2 + 0.5 * rank_id/len(tmp_dict) + 0.2*(tmp_cut/(abs(tmp_cut)+conf.EPS))/len(tmp_dict)

            tmp_score = ratio_map['money_type']*(0.5*tmp_score + 0.5)
            bill['fu_num'] += tmp_score


    if money_mode == 12:
        for bill in bills:
            tmp_cut = bill['usableAmount'] - payment
            if -conf.EPS < tmp_cut < conf.EPS:
                tmp_cut = 0
            else:
                if tmp_cut > 0:
                    tmp_cut = abs(tmp_cut) + conf.EPS
                else:
                    tmp_cut = abs(tmp_cut) - conf.EPS
            bill['tmp_cut'] = tmp_cut
        sorted_bill = sorted(bills, key=lambda k: k['tmp_cut'], reverse=True)
        tmp_dict = {}
        last_p = -100
        last_p_ind = -1
        for bill in sorted_bill:
            if not bill['tmp_cut'] == last_p:
                last_p_ind += 1
                last_p = bill['tmp_cut']
            tmp_dict[bill['id']] = last_p_ind
        for bill in bills:
            if abs(bill['tmp_cut']) < 4*conf.EPS:
                bill['fu_num'] += ratio_map['money_type']
                continue
            tmp_cut = bill['usableAmount'] - payment
            rank_id = tmp_dict[bill['id']]
            tmp_score = 0.2 + 0.5 * rank_id/len(tmp_dict) - 0.2*(tmp_cut/(abs(tmp_cut)+conf.EPS))/len(tmp_dict)

            tmp_score = ratio_map['money_type'] * (0.5 * tmp_score + 0.5)
            bill['fu_num'] += tmp_score


    if money_mode == 13:
        for bill in bills:
            tmp_fu = 1 - bill['usableAmount']/max_pay
            bill['fu_num'] += ratio_map['money_type']*(0.5*tmp_fu+0.5)







def fuyu_sort_num(bills, is_back_path = False, org_name = '', back_path = [], first_instance = '', sort_level_blob = None, payment = None):
    accept_map = {
        'CDCWGS03': 9,
        'CDCWGS02': 8,
        'CDCWGS01': 7,
        'CDYH05': 6,
        'CDYH04': 5,
        'CDYH03': 4,
        'CDYH02': 3,
        'CDYH01': 2,
        'unkown': 10,
    }
    max_pay = 1
    for bill in bills:
        if bill['usableAmount'] > max_pay:
            max_pay = bill['usableAmount']
    ratio_map = get_sort_ratio(sort_level_blob)
    all_days = 0
    num_days = 0

    for bill in bills:
        if 'endDays' in bill:
            num_days += 1
            all_days += bill['endDays']
    for bill in bills:
        bill['fu_num'] = 0
    mean_days = all_days/(num_days+2)

    ## 增加 到期期限评分
    for bill in bills:
        if 'endDays' in bill:
            bill['fu_num'] = (bill['endDays']+2)/mean_days*ratio_map['time']
        else:
            pass

    ## 增加 背书路径和组织的评分

    if is_back_path:
        for bill in bills:
            caculate_back_path_score(bill, back_path, 1, org_name, ratio_map['org'])

    else:
        for bill in bills:
            if bill['orgId'] == org_name:
                bill['fu_num'] += 3*ratio_map['org']
            else:
                pass
    ##承兑人 评分

    for bill in bills:
        if not 'acceptorType' in bill:
            continue
        if bill['acceptorType'] in accept_map:
            bill['fu_num'] += ratio_map['accept']/2 * accept_map[bill['acceptorType']]
        else:
            pass
    #新老票据 评分

    for bill in bills:
        tmp_score = 1
        if bill.get('isSplit', '0') == '1':
            tmp_score = 1
        else:
            if bill.get('childBillFrom', None) is None and bill.get('childBillTo', None) is None:
                tmp_score = 8
            else:
                tmp_score = 2
        bill['fu_num'] += ratio_map['bill_type']*tmp_score

    for bill in bills:
        bill['fu_num'] += bill['usableAmount']/max_pay

    if not payment is None:
        for bill in bills:
            if payment-conf.EPS < bill['usableAmount'] < payment + conf.EPS:
                bill['fu_num'] += ratio_map['money_type']*5
            else:
                pass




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
        c_bill = db.bill_element(bill['id'], math.ceil(cut_amount_i), bill['usableAmount'], bill['fu_num'])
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




def wrap_bills_v3_fenduan(bills, sortmode, cut_ratio, is_split='0'):
    # if len(bills) >= 2000:
    #     nt = list(range(len(bills)))
    #     pt = random.sample(nt, k=2000)
    #     bills = [bills[c] for c in pt]
    cut_num = 0.0
    new_bill_list = []
    id2amount_map = {}
    for bill in bills:
        cut_amount_i = bill['usableAmount']/cut_ratio
        cut_num += cut_amount_i-int(cut_amount_i)
        # if bill['isSplit'] == is_split:
        id2amount_map[bill['id']] = bill['usableAmount']
        c_bill = db.bill_element(bill['id'], math.ceil(cut_amount_i), bill['usableAmount'], bill['fu_num'])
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





def wrap_bill_ai_v2_res(schemes_step2, bills_map, left_bill_split, step1_res_bills, minSplitAmount, residual, payment, is_best=False, candi_used=None):
    #这边约定票据用完了就赋值None
    res = schemes_step2
    res_bills = []
    leftpayamount = schemes_step2['leftpayamount']
    for bill in step1_res_bills:
        tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None, 'childBillTo': None}
        res_bills.append(tmp)
    for bill_ss in schemes_step2['billVos']:
        bill_id = bill_ss
        ch_bill = bills_map[bill_id]
        tmp = {'id': ch_bill['id'], 'useAmount': ch_bill['usableAmount'], 'childBillFrom': None, 'childBillTo': None}
        res_bills.append(tmp)
    res.pop('billVos')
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


def is_success(schema, residual, bill_num=None):
    if not bill_num is None:
        if len(schema['billVos']) > bill_num:
            return False
    if schema['leftpayamount'] > residual + 0.01:
        return False
    else:
        return True


def set_filter_bill(bill_list, used_set):
    res = []
    for bill in bill_list:
        if bill['id'] in used_set:
            continue
        res.append(bill)
    return res




def wrap_bill_ai_v2_res_presplit_only(schemes_step2, bills_map, left_bill_split, step1_res_bills, minSplitAmount, residual, payment, is_best=False, max_need=1, input = None):
    candi_map = {}
    #这边约定票据用完了就赋值None
    res = schemes_step2
    res_bills = []
    leftpayamount = schemes_step2['leftpayamount']
    for bill in step1_res_bills:
        tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None, 'childBillTo': None}
        res_bills.append(tmp)
    for bill_ss in schemes_step2['billVos']:
        bill_id = bill_ss
        ch_bill = bills_map[bill_id]
        tmp = {'id': ch_bill['id'], 'useAmount': ch_bill['usableAmount'], 'childBillFrom': None, 'childBillTo': None}
        res_bills.append(tmp)
    res.pop('billVos')
    sorted_left_bill_split = sorted(left_bill_split, key=lambda k: k['usableAmount'])
    for bill in sorted_left_bill_split[::-1]:
        if len(candi_map) >= max_need:
            break
        if leftpayamount <= 0.001:
            break
        if not is_best:
            if leftpayamount <= residual:
                break
        # if leftpayamount <= minSplitAmount:
        #     break
        if not input is None:
            if leftpayamount <= conf.EPS + input.minNeedSpiltAmount:
                break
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
            if bill['isSplit'] == '0':
                continue
            tmp = {'id': bill['id'], 'useAmount': leftpayamount, 'childBillFrom': None,
                   'childBillTo': None}
            res_bills.append(tmp)
            candi_map[bill['id']] = leftpayamount
            leftpayamount = 0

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


def wrap_bill_ai_v2_res_presplit(schemes_step2, bills_map, left_bill_split, step1_res_bills, minSplitAmount, residual, payment, is_best=False):
    candi_map = {}
    #这边约定票据用完了就赋值None
    res = schemes_step2
    res_bills = []
    leftpayamount = schemes_step2['leftpayamount']
    for bill in step1_res_bills:
        tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None, 'childBillTo': None}
        res_bills.append(tmp)
    for bill_ss in schemes_step2['billVos']:
        bill_id = bill_ss
        ch_bill = bills_map[bill_id]
        tmp = {'id': ch_bill['id'], 'useAmount': ch_bill['usableAmount'], 'childBillFrom': None, 'childBillTo': None}
        res_bills.append(tmp)
    res.pop('billVos')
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
            candi_map[bill['id']] = leftpayamount
            leftpayamount = 0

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




def main_match_v3(input, filter_instance, num_days, sortrules):
    bills = input.bills
    org_id = input.orgId
    back_path_list = input.backPath
    for bill in bills:
        if not 'ordId' in bill:
            bill['orgId'] = org_id
    if filter_instance == 'time':
        bills = filter_time(bills, num_days)
    if filter_instance == 'org':
        bills = filter_org(bills, input.orgId)
    payamount = input.payamount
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

    is_back_path = False
    for sort_blob in sortrules:
        sortlevel = sort_blob['sortLevel']
        propertiesKey = int(sort_blob['propertiesKey'])
        propertiesValue = int(sort_blob['propertiesValue'])

        if propertiesKey == 3 and propertiesValue == 2:
            is_back_path = True


    fuyu_sort_num(bills, is_back_path, org_id, back_path_list, sortrules, sort_level_blob=input.sortRules, payment = payamount)
    res_split_bills, res_old_bills, res_new_bills = split_bill(bills)  # 默认


    res_old_bills = sorted(res_old_bills, key=lambda a: a['fu_num'])
    res_new_bills = sorted(res_new_bills, key=lambda a: a['fu_num'])
    res_split_bills = sorted(res_split_bills, key=lambda a: a['fu_num'])

    # tmp_all.extend(res_old_bills)
    # tmp_all.extend(res_new_bills)
    # tmp_all.extend(res_split_bills)
    tmp_all.extend(res_old_bills)
    tmp_all.extend(res_new_bills)
    tmp_all.extend(res_split_bills)

    schemes_step2 = None


    ## 删选出刚好 匹配交易金额的票据
    for bill in tmp_all[::-1]:
        if input.payamount - conf.EPS < bill['usableAmount'] < input.payamount + conf.EPS:
            tmp = {'id': bill['id'], 'useAmount': bill['usableAmount'], 'childBillFrom': None,
                   'childBillTo': None}
            schemes_step2 = {
                'payment_order_id': '',
                'payamount': input.payamount,
                'leftpayamount': 0,
                'billVos': [tmp],
                'residual': input.residual,
                'minSplitAmount': input.minSplitAmount
            }

            return schemes_step2, True
    step1_bills_no_split, left_bills_old, step1_payment = succeed_2000_process_v2(res_old_bills, conf.MAX_RESIDULE // 2,
                                                                                  payamount)

    iis = payamount - step1_payment

    step1_bills_new, left_bills_new, step2_payment = succeed_2000_process_v2(res_new_bills,
                                                                             conf.MAX_RESIDULE // 2,
                                                                             iis)

    iis = iis - step2_payment

    step1_bills_split, left_bills_split, step3_payment = succeed_2000_process_v2(res_split_bills,
                                                                                 conf.MAX_RESIDULE // 2, iis)
    iis = iis - step3_payment
    if input.sortmode in [1, 2, 3]:
        payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, 0)
    else:
        payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, input.residual)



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
            'payment_order_id': '',
            'payamount': iis,
            'leftpayamount': iis,
            'billVos': [],
            'residual': input.residual,
            'minSplitAmount': input.minSplitAmount
        }


    else:
        resl = input.residual
        if input.residual >= 214748364:
            resl = 214748364
        st = db.db_process_v3(new_bill_list, int(payamount_def), int(resl), is_best, iis, input.billCanSelectedNum, int(0))
        schemes_step2 = {
            'payment_order_id': '',
            'payamount': payamount,
            'leftpayamount': iis - st.amount_sum,
            'billVos': [p.id for p in st.detail],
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
    # sorted_left_bills_no_split = sorted(left_bills_no_split, key=lambda a: a['usableAmount'])
    sorted_left_bills_no_split = left_bills_no_split
    for tt in sorted_left_bills_no_split:
        if input.sortmode in [0, 4]:
            if leftpayamount <= input.residual:
                break
        if tt['usableAmount'] <= leftpayamount + conf.EPS:
            schemes_step2['billVos'].append(tt['id'])
            leftpayamount = leftpayamount - tt['usableAmount']

        else:
            break

    schemes_step2['leftpayamount'] = leftpayamount
    res = wrap_bill_ai_v2_res(schemes_step2, bills_map, left_bills_split, step1_res_bills, input.minSplitAmount,
                              input.residual, payamount, is_best)
    res['leftpayamount'] = round(res['leftpayamount'], 2)
    billvos = res['billVos']
    for bill in billvos:
        bill['useAmount'] = round(bill['useAmount'], 2)

    at = is_success(schemes_step2, input.residual)
    return res, at


def filter_accept(bills):
    res = []
    for bill in bills:
        if bill['acceptorType'] == 'unkown':
            res.append(bill)
    return res



def is_set_preorder(tmp_all):
    if tmp_all == []:
        return False
    else:
        if (tmp_all[-1]['fu_num'] - tmp_all[0]['fu_num'])<0.01:
            return False
        else:
            return True



def main_match_batch_single_v3(input, payment_blob, filter_instance, num_days, sortrules, used_set, all_bill_map, back_path_list, is_force_delete = True):
    is_old_sort = False
    for tlp in input.sortRules:
        if tlp['propertiesKey'] == '5':
            is_old_sort = True
    payamount = payment_blob['amount']
    org_id = payment_blob['orgId']
    bills = payment_blob['bills']
    for bill in bills:
        if bill['id'] in all_bill_map:
            bill['usableAmount'] = all_bill_map[bill['id']]['usableAmount']
        if not 'orgId' in bill:
            bill['orgId'] = payment_blob.get('orgId', '')
    # back_path_list = payment_blob['backPath']
    if filter_instance == 'accept':
        if is_force_delete == True:
            bills = filter_accept(bills)


    if filter_instance == 'time':
        if is_force_delete == True:
            bills = filter_time(bills, num_days)

    if filter_instance == 'org':
        if 'orgId' in payment_blob:
            if is_force_delete == True:
                bills = filter_org(bills, payment_blob['orgId'])
        else:
            bills = filter_org(bills, '')
    bills_filtered = set_filter_bill(bills, used_set)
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
    is_back_path = False
    for sort_blob in sortrules:
        sortlevel = sort_blob['sortLevel']
        propertiesKey = int(sort_blob['propertiesKey'])
        propertiesValue = int(sort_blob['propertiesValue'])

        if propertiesKey == 3 and propertiesValue == 2:
            is_back_path = True

    fuyu_sort_num(bills_filtered, is_back_path, org_id, back_path_list, first_instance=filter_instance, sort_level_blob=input.sortRules, payment = payamount)


    res_split_bills, res_old_bills, res_new_bills = split_bill(bills_filtered)  # 默认

    res_old_bills = sorted(res_old_bills, key=lambda a: a['fu_num'])
    res_new_bills = sorted(res_new_bills, key=lambda a: a['fu_num'])
    res_split_bills = sorted(res_split_bills, key=lambda a: a['fu_num'])

    tmp_all.extend(res_old_bills)
    tmp_all.extend(res_new_bills)
    tmp_all.extend(res_split_bills)
    tmp_all = sorted(tmp_all, key=lambda a: a['fu_num'])
    #todo 这里严格按照fu_num 来进行排序了

    is_set = is_set_preorder(tmp_all)    #todo 判断是否设置了优先级

    schemes_step2 = {
        'payment_order_id': payment_blob['id'],
        'payamount': payamount,
        'leftpayamount': payamount,
        'billVos': [],
        'residual': input.residual,
        'minSplitAmount': input.minSplitAmount
    }
    # if filter_instance in ['org', 'time', 'accept', 'bill_type', '']:
    tmp_pay = payamount
    tmp_use_r = {}

    #todo 排除没有进行配置优先级的情况
    retry_num = 0
    max_retry_num = 1
    last_bill_id = None
    last_bill_pay = None
    last_bill_ind = None
    i = 0
    while True:
        if i == len(tmp_all):
            if retry_num < max_retry_num:
                if last_bill_ind is None:
                    break
                else:
                    last_now_ind = len(tmp_all) - 1 - last_bill_ind
                    if not last_bill_id is None:
                        tmp_use_r.pop(last_bill_id)
                        tmp_pay += last_bill_pay
                        new_tmp = []
                        new_tmp.append(tmp_all[last_now_ind])
                        new_tmp.extend(tmp_all[0:last_now_ind])
                        new_tmp.extend(tmp_all[last_now_ind+1:])
                        tmp_all = new_tmp
                        retry_num += 1
                        i = last_bill_ind
        if i >= len(tmp_all):
            break
        now_ind = len(tmp_all) - 1 - i
        bill = tmp_all[now_ind]

        if not is_set:
            break
        bill_amount_i = bill['usableAmount']
        if tmp_pay - conf.EPS < bill_amount_i < tmp_pay + conf.EPS:
            tmp_use_r[bill['id']] = tmp_pay
            tmp_pay = 0
            break
        if bill_amount_i < tmp_pay:
            if len(tmp_use_r) == input.billCanSelectedNum-1 and tmp_pay - bill_amount_i > input.residual:
                i +=1
                continue
            last_bill_id = bill['id']
            last_bill_pay = bill['usableAmount']
            last_bill_ind = i
            tmp_use_r[bill['id']] = bill_amount_i
            tmp_pay -= bill_amount_i
        else:
            if tmp_pay < input.residual + conf.EPS and input.sortmode in ['0', '4']:
                break
            # if bill_amount_i - tmp_pay <= input.minSplitAmount + conf.EPS:
            #     continue
            if bill['isSplit'] == '1':
                if tmp_pay <= input.minNeedSpiltAmount - conf.EPS:
                    i += 1
                    continue
                if bill_amount_i - tmp_pay < input.minSplitAmount - conf.EPS:
                    i +=1
                    continue
                else:
                    tmp_use_r[bill['id']] = tmp_pay
                    tmp_pay = 0
                    break
            else:
                i += 1
                continue

        i += 1

    if filter_instance in ['org', 'time', 'accept', 'bill_type']:
    #todo 这里进行一轮优先匹配
        if tmp_pay < input.residual+conf.EPS and len(tmp_use_r) <= input.billCanSelectedNum:
            tmp_bill_out = []
            for bill_id in tmp_use_r:
                tmp = {'id': bill_id, 'useAmount': tmp_use_r[bill_id], 'childBillFrom': None,
                       'childBillTo': None}
                tmp_bill_out.append(tmp)
                if all_bill_map[bill_id]['usableAmount'] - conf.EPS < tmp_use_r[bill_id] < all_bill_map[bill_id]['usableAmount'] + conf.EPS:
                    used_set.add(bill_id)
                    all_bill_map[bill_id]['usableAmount'] = 0
                else:
                    all_bill_map[bill_id]['usableAmount'] = all_bill_map[bill_id]['usableAmount'] - tmp_use_r[bill_id]
            schemes_step2['billVos'] = tmp_bill_out
            schemes_step2['leftpayamount'] = round(tmp_pay, 2)
            return schemes_step2, True
        else:
            pass
    else:
        if tmp_pay == 0:
            if tmp_pay < input.residual + conf.EPS and len(tmp_use_r) <= input.billCanSelectedNum:
                tmp_bill_out = []
                for bill_id in tmp_use_r:
                    tmp = {'id': bill_id, 'useAmount': tmp_use_r[bill_id], 'childBillFrom': None,
                           'childBillTo': None}
                    tmp_bill_out.append(tmp)
                    if all_bill_map[bill_id]['usableAmount'] - conf.EPS < tmp_use_r[bill_id] < all_bill_map[bill_id][
                        'usableAmount'] + conf.EPS:
                        used_set.add(bill_id)
                        all_bill_map[bill_id]['usableAmount'] = 0
                    else:
                        all_bill_map[bill_id]['usableAmount'] = all_bill_map[bill_id]['usableAmount'] - tmp_use_r[
                            bill_id]
                schemes_step2['billVos'] = tmp_bill_out
                schemes_step2['leftpayamount'] = tmp_pay
                return schemes_step2, True
            else:
                pass

        else:
            for bill in tmp_all[::-1]:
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
        return schemes_step2, True

    candi_used = []

    step1_bills_no_split, left_bills_old, step1_payment = succeed_2000_process_v2(res_old_bills, conf.MAX_RESIDULE // 2,
                                                                                  payamount)
    iis = payamount - step1_payment

    for t in step1_bills_no_split:
        candi_used.append(t['id'])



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

    if input.sortmode in [1, 2, 3]:
        payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, 0)
    else:
        payamount_def, cut_ratio = define_payamount(iis, conf.COMPUTE_MAX, input.residual)
    #todo 这里表示的是不管怎么样整票匹配不可拆票先用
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
            'payamount': round(payamount, 2),
            'leftpayamount': round(iis, 2),
            'billVos': [],
            'residual': input.residual,
            'minSplitAmount': input.minSplitAmount
        }
        return schemes_step2, False
    else:
        resl = input.residual
        if input.residual >= 214748364:
            resl = 214748364
        if is_set:
            new_bill_list = sorted(new_bill_list, key=lambda a: a.fu_number)
        else:
            new_bill_list = sorted(new_bill_list, key=lambda a: a.amount)
        st = db.db_process_v4(new_bill_list, int(payamount_def), int(resl), is_best, iis, input.billCanSelectedNum, int(0))

        # fw = open('/mnt/e/项目/配票/测试日志/debug/aa4.txt', 'w')
        # for j_bill in new_bill_list:
        #     j_tmp = '{}\t{}\t{}\t{}\n'.format(j_bill.id, j_bill.amount, j_bill.raw_amount, j_bill.fu_number)
        #     fw.write(j_tmp)
        # fw.flush()

        if st == []:
            st = TmpReturn()
        else:
            st = [kkl for kkl in st if (iis - kkl.amount_sum < resl or len(kkl.detail) <= input.billCanSelectedNum)]
            #todo 这边可以选择策略
            if is_set:
                st = sorted(st, key=lambda k: k.fu_number_sum)
            else:
                st = sorted(st, key = lambda k: len(k.detail), reverse=True)
            if st == []:
                st = TmpReturn()
            else:
                st = st[-1]

        schemes_step2 = {
            'payment_order_id': payment_blob['id'],
            'payamount': payamount,
            'leftpayamount': iis - st.amount_sum,
            'billVos': [p.id for p in st.detail],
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

    sorted_left_bills_no_split = left_bills_no_split

    left_bills_all = []
    left_bills_all.extend(left_bills_old)
    left_bills_all.extend(left_bills_new)
    left_bills_all.extend(left_bills_split)

    left_bills_all = sorted(left_bills_all, key = lambda a: a['usableAmount'])

    if is_old_sort:
        for tt in sorted_left_bills_no_split:
            if input.sortmode in [0, 4]:
                if leftpayamount <= input.residual:
                    break
            if tt['usableAmount'] <= leftpayamount + conf.EPS:
                schemes_step2['billVos'].append(tt['id'])
                leftpayamount = leftpayamount - tt['usableAmount']
                candi_used.append(tt['id'])
            else:
                break


        schemes_step2['leftpayamount'] = leftpayamount
        max_need = input.billCanSelectedNum - len(st.detail)
        res, candi_map = wrap_bill_ai_v2_res_presplit_only(schemes_step2, bills_map, left_bills_split, step1_res_bills,
                                                      input.minSplitAmount,
                                                      input.residual, payamount, is_best, max_need, input)
    else:
        schemes_step2['leftpayamount'] = leftpayamount
        max_need = input.billCanSelectedNum - len(st.detail)
        res, candi_map = wrap_bill_ai_v2_res_presplit_only(schemes_step2, bills_map, left_bills_all, step1_res_bills,
                                                           input.minSplitAmount,
                                                           input.residual, payamount, is_best, max_need, input)

    at = is_success(res, input.residual, input.billCanSelectedNum)

    if at == False:
        pass
    else:
        for id in candi_used:
            used_set.add(id)
        if input.isPreresolution == '1':
            for id in candi_map:
                useable_amount_j = all_bill_map[id]['usableAmount']
                candi_use_j = candi_map[id]
                if useable_amount_j - candi_use_j < input.minSplitAmount + 0.001:
                    used_set.add(id)
                else:
                    all_bill_map[id]['usableAmount'] = all_bill_map[id]['usableAmount'] - candi_use_j
        else:
            for id in candi_map:
                used_set.add(id)

    res['leftpayamount'] = round(res['leftpayamount'], 2)
    billvos = res['billVos']
    for bill in billvos:
        bill['useAmount'] = round(bill['useAmount'], 2)

    if at ==False:
        res = {
            'payment_order_id': payment_blob['id'],
            'payamount': round(payamount, 2),
            'leftpayamount': round(payamount, 2),
            'billVos': [],
            'residual': round(input.residual,2),
            'minSplitAmount': input.minSplitAmount
        }
    return res, at


class bill_stack:
    def __init__(self):
        self.list = []
        self.num_sum = 0
        self.last_epoch_num = -1
    def push(self, el, amount = None):
        if amount is None:
            self.num_sum += el['usableAmount']
            el['tmp_use'] = el['usableAmount']
        else:
            self.num_sum += amount
            el['tmp_use'] = amount
        self.list.append(el)

    def pop(self):
        el = self.list.pop()
        self.num_sum -= el['tmp_use']
        return el



def wrap_used_bill_no_split(bill_id_list, all_bill_map):
    res = []
    for bill_id_i in bill_id_list:
        bill = all_bill_map[bill_id_i]
        tmp = {'id': bill['id'], 'useAmount': round(bill['usableAmount'], 2), 'childBillFrom': None,
               'childBillTo': None}
        res.append(tmp)
    return res





def update_map_all(bill_list, all_bill_map, used_set, is_pre_split = '0'):
    bill_list = copy.deepcopy(bill_list)
    if is_pre_split == '0':
        for bill in bill_list:

            used_set.add(bill['id'])

    else:
        for bill in bill_list:
            if not 'useAmount' in bill:
                bill['useAmount'] = bill['usableAmount']
            lk_map_bill = all_bill_map[bill['id']]
            if abs(bill['useAmount'] - lk_map_bill['usableAmount']) < conf.EPS:
                used_set.add(bill['id'])
            else:
                lk_map_bill['usableAmount'] = round(lk_map_bill['usableAmount']-bill['useAmount'], 2)
                all_bill_map[bill['id']] = lk_map_bill
