from fastapi import FastAPI, Request, UploadFile, File, BackgroundTasks, Depends
from schema import SingleBill, BatchBill, BatchBillNew
import math
import random
import conf
import time
import gc
import db
app = FastAPI()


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


def succeed_2000_process_v2(split_bill, no_split_bill, max_residul, payment):
    bill_len_no_split = len(no_split_bill)
    bill_len_split = len(split_bill)
    sorted_bill_no_split = sorted(no_split_bill, key=lambda k: k['amount'], reverse=True)
    sorted_bill_split = sorted(split_bill, key=lambda k: k['amount'], reverse=True)

    if len(no_split_bill) > 10:
        media_amount_no_split = sorted_bill_no_split[int(no_split_bill/3)]['amount'] + sorted_bill_no_split[int(no_split_bill*2/3)]['amount']
    else:
        media_amount_no_split = 1

    if len(split_bill) > 10:
        media_amount_split = sorted_bill_split[int(split_bill / 3)]['amount'] + \
                                sorted_bill_split[int(split_bill * 2 / 3)]['amount']
    else:
        media_amount_split = 1



    max_residul_shift_no_split = min(max_residul, media_amount_no_split*conf.FILTER_LEFT_NUM)   #todo 留下的更小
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


def wrap_bills_v2(bills, sortmode, cut_ratio, is_split=0):
    if len(bills) >= 2000:
        bills = random.sample(bills, k=2000)

    cut_num = 0.0
    new_bill_list = []
    id2amount_map = {}
    for bill in bills:
        cut_amount_i = bill['amount']/cut_ratio
        cut_num += cut_amount_i-int(cut_amount_i)
        if bill['is_splitable'] == is_split:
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
    res1 = []
    res2 = []
    for bill in bills:
        if bill['is_splitable']==True:
            res2.append(bill)
        else:
            res1.append(bills)
    return res1, res2


@app.post('/bill_AI_v2', description='单次配票模式')
async def bill_ai_v2(input:SingleBill):
    print('sortmode___{}, payment____{}, bill_Bum____{}'.format(input.sortmode, input.payamount, len(input.bills)))
    t1 = time.time()
    payamount = input.payamount
    payamount_def, cut_ratio = define_payamount(payamount, conf.COMPUTE_MAX)
    bills = input.bills
    no_split_bills, split_bills = split_bill(bills)

    step1_bills, left_bills, step1_payment = succeed_2000_process(bills, 100000000, payamount)
    id2amount_map, new_bill_list, is_best = wrap_bills_v2(bills, input.sortmode, cut_ratio, 0)

    tmp_left = payamount - st.amount_sum
    tmp_left_def, cut_ratio_def = define_payamount(tmp_left, conf.COMPUTE_MAX)
    id2amount_map_left, new_bill_list_left, is_best_left = wrap_bills_v2(bills, input.sortmode, cut_ratio, 1)
    schemes_step1 = {
        'payment_order_id': '',
        'payamount': payamount,
        'leftpayamount': payamount - st.amount_sum,
        'billids': [{'id': p.id, 'amount': id2amount_map[p.id]} for p in st.detail]
    }
    # if len(id2amount_map_left) == 0 or tmp_left <= input.threshold or (tmp_left <= input.residual and (not is_best)):
    if len(id2amount_map_left) == 0 or tmp_left <= input.threshold:
        t2 = time.time()
        return {'success': 1, 'schemes': schemes_step1, 'time': t2-t1}

    else:

        st_left = db.db_process_v2(new_bill_list_left, int(tmp_left_def), int(input.residual), is_best, float(tmp_left), 0)
        step2_now_payment = st.amount_sum + st_left.amount_sum
        left_step2 = payamount - step2_now_payment
        schemes_step1['billids'].extend([{'id': p.id, 'amount': id2amount_map_left[p.id]} for p in st_left.detail])
        schemes_step2 = {
            'payment_order_id': '',
            'payamount': payamount,
            'leftpayamount': left_step2,
            'billids': schemes_step1['billids']
        }
        for ps in st_left.detail:
            id2amount_map_left.pop(ps.id)
        # if left_step2 <= input.threshold or (left_step2 <= input.residual and (not is_best)):
        if left_step2 <= input.threshold:
            t2 = time.time()
            return {'success': 1, 'schemes': schemes_step2, 'time': t2 - t1}
        else:
            map_left_item = id2amount_map_left.items()
            map_left_item_sorted = sorted(map_left_item, key=lambda s: s[0])
            for td in map_left_item_sorted:
                if td[1] + step2_now_payment <=payamount:
                    step2_now_payment += td[1]
                    left_step2 -= td[1]
                    tmp_bill = {'id': td[0], 'amount': td[1]}
                    schemes_step2['billids'].append(tmp_bill)
                else:
                    tmp_bill = {'id': td[0], 'amount': payamount - step2_now_payment}
                    schemes_step2['billids'].append(tmp_bill)
                    step2_now_payment = payamount
                    left_step2 = 0
                    break

                if left_step2 <= input.threshold:
                    break

            t2 = time.time()
            schemes_step2['leftpayamount'] = 0
            return {'success': 1, 'schemes': schemes_step2, 'time': t2 - t1}






@app.post('/bill_AI', description='单次配票模式')
async def bill_ai(input:SingleBill):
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
            'billids': []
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
            'billids': []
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







@app.post('/bill_AI_batch_new', description='新的批量票据处理接口')
async def bill_ai_batch_new(input: BatchBillNew):
    payment_order_list = input.payment_order_list
    print(input.sortmode)
    print(input.residual)
    # print(input.payment_order_list)
    used_set = set()
    schemas = []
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
    t2 = time.time()
    return {'success': 1, 'schemes': schemas, 'total_time': t2 - t1, 'completed_num': len(payment_order_list)}