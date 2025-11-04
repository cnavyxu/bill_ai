#-- coding: utf-8 --
#@time : 
#@author : weidong
#@email : jiangwd1598@fingard.com
#@software: pycharm


# coding: utf-8
import tornado.ioloop, datetime
from tornado.web import Application, RequestHandler
from concurrent.futures import ThreadPoolExecutor
from tornado.gen import coroutine
from tornado.concurrent import run_on_executor
import json
import math
import psutil
import numpy as np
import sys
import pandas as pd
import random
import time
import traceback

print_ = 0


# 记录票据信息
class bill():
    def __init__(self, amount, id_, order):
        self.amount = math.ceil(amount * 100)
        self.id_ = id_
        self.order = order
        self.used = False


# 末尾0数
def f_tail_0_digits(num):
    tail_0_digits = 0
    remainder = num % 10
    while (num > 0) and (remainder == 0):
        num //= 10
        remainder = num % 10
        tail_0_digits += 1
    return tail_0_digits


# 位数
def f_digits(num):
    digits = 1
    while num > 1:
        num //= 10
        digits += 1
    return digits


# 内存
def f_memory(bill_num, c, residual, log):
    mem = psutil.virtual_memory()
    free_memory = mem.free
    amount_digits = f_digits(c)
    for memory_limit_0_digits in range(amount_digits):
        if bill_num * c * 5 < free_memory:
            break
        c //= 10
        residual //= 10
    log.append({
        'free_memory': round(free_memory / 1024 ** 3, 3),
        'estimated_use_memory': round(bill_num * c * 4 / 1024 ** 3, 3),
        'memory_limit_0_digits': memory_limit_0_digits})
    print(log[-1])
    return memory_limit_0_digits, c, residual


# 求最优配票方案
def f_dp(b1, c1, constitue, residual1, best, log):
    # b1 = copy.deepcopy(b)
    dp = np.zeros((len(b1) + 1, c1 + 1), dtype='int32')
    memory = sys.getsizeof(dp) / 1024 ** 3
    free_bill_num = len(b1)
    for i in range(1, len(b1) + 1):
        bi_amount = b1[i - 1].memory_limit_amount
        dp[i] = np.max((
            dp[i - 1],
            np.hstack((
                np.zeros(bi_amount),
                dp[i - 1][0:c1 - bi_amount + 1] + bi_amount))
        ),
            0)
        if not best and (c1 - dp[i][-1] < residual1):  # todo 这好像有点问题x
            log.append({'i': i, 'c1': c1, 'dp': dp[i][-1], 'residual1': residual1})
            print(log[-1])
            break

    dp = dp[:(i + 1)]
    b1 = b1[:i]
    log.append({
        'free_bill_num': free_bill_num,
        'used_bill_num_range': i,
        'real_used_memory': memory,
        'memory_limit_payamount': c1,
        'memory_limit_best_amount': dp[-1][-1],
        'residual': residual1})
    print(log[-1])

    def get_constitue(sub_dp, sub_b):
        if sub_dp[-1][-1] == 0:
            return

        def f_judge(sub_dp, sub_b):
            if sub_dp.shape[1] - sub_b[-1].memory_limit_amount - 1 >= 0:
                if sub_dp[-1][-1] == sub_dp[-2][
                    sub_dp.shape[1] - sub_b[-1].memory_limit_amount - 1] + sub_b[-1].memory_limit_amount:
                    return True
            return False

        while not f_judge(sub_dp, sub_b):
            sub_dp = sub_dp[:-1]
            sub_b = sub_b[:-1]
        constitue.append(sub_b[-1])
        sub_b[-1].used = True
        get_constitue(sub_dp[:-1, :-sub_b[-1].memory_limit_amount], sub_b[:-1])

    get_constitue(dp, b1)
    return constitue


# 预处理，对票据排序
def f_pretreatment(w, c, sortmode=1):
    bills = pd.DataFrame({
        'amount': [a['amount'] for a in w]},
        index=[a['id'] for a in w])
    del w
    bills = bills[(bills['amount'] <= c) & (bills['amount'] > 0)]
    if sortmode == 1:
        # 票据从小到大排
        bills.sort_values(by='amount', inplace=True)  # , ascending=False)
    elif (sortmode == 2) and (len(bills) < 5):
        bills.sort_values(by='amount', inplace=True)
    elif (sortmode == 2) and (len(bills) >= 5):
        # if len(bills) < 5:
        #     return "小于支付金额的bill_num小于5，不需要使用伪随机智能配票，请选择大票优先模式或随机模式。"
        bills.sort_values(by='amount', inplace=True)
        random_sort = list(bills.index)
        random_sort1 = random_sort[0:5].copy()
        random.shuffle(random_sort1)
        for i in range(1, len(bills) // 5):
            random_sort2 = random_sort[i * 5: i * 5 + 5].copy()
            random.shuffle(random_sort2)
            random_sort1 += random_sort2
        random_sort1 += random_sort[len(bills) // 5 * 5:]
        random_sort2 = random_sort1[len(random_sort1) - 5:].copy()
        random.shuffle(random_sort2)
        random_sort1 = random_sort1[:-5] + random_sort2
        bills = bills.loc[random_sort1, :]
    elif sortmode == 0:
        temp = bills.copy()
        temp['id'] = temp.index.tolist()

        def f_p(x):
            return (x ** 0.2) * random.random()

        temp['p'] = temp['amount'].apply(f_p)

        bills = temp.sort_values(by='p', ascending=False)
    else:
        # 票据顺序随机
        random_sort = list(bills.index)
        random.shuffle(random_sort)
        bills = bills.loc[random_sort, :]
    return bills


# w:票据金额和id
# c:付款单金额
# sortmode=0:尾差范围内金额偏优。尾差小于等于参数值就停。票据按金额排序，大票在前概率高，使得以大票为主，减少票据数量（巨石新）
# sortmode=1:尾差最小且大额优先。尾差达到最小才停。票据严格按金额排序，大票在前
# sortmode=2:尾差最小且大额偏优。尾差达到最小才停。票据按金额排序，大票在前概率高（方法与sortmode=0不同）
# sortmode=3:尾差最小且金额随机。尾差达到最小才停。票据随机排序（安姆科）
# sortmode=4:尾差范围内金额随机。尾差小于等于参数值就停。票据随机排序（巨石旧）
# sortmode=5:尾差范围内大额优先。尾差小于等于参数值就停。票据严格按金额排序，大票在前（未实现）

# 单次配票
def pack(w, c, payment_order_id='', sortmode=0, residual=10000):
    log = []
    try:
        t1 = time.time()
        c_original = c
        if sortmode in [1, 2, 3]:
            best = True
            residual = 0
        else:
            best = False
        print()
        log.append(datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        print(log[-1])
        t = [time.time()]
        bills = f_pretreatment(w, c, sortmode)
        t.append(time.time())
        print('pretreatment', t[-1] - t[-2], 'second')

        if isinstance(bills, str):
            log.append(bills)
            print(log[-1])
            return {'success': 0, 'mesg': bills}, log

        b = [bill(bills['amount'].values[i], bills.index[i], i) for i in range(len(bills))]
        c = int(c * 100)
        residual = int(residual * 100)  # todo 这里可以优化
        log.append(
            {'mode': sortmode, 'total_bill_num': len(w), 'free_bill_num': len(b), 'payamount': c, 'residual': residual})
        print(log[-1])
        tail_0_digits = min(min([f_tail_0_digits(i.amount) for i in b]), f_tail_0_digits(c))
        for i in b:
            i.dislodge_0_amount = i.amount // 10 ** tail_0_digits

        c0 = c // 10 ** tail_0_digits
        residual0 = residual // 10 ** tail_0_digits
        b0 = [i for i in b if (i.dislodge_0_amount > 0) and (i.dislodge_0_amount <= c0) and (not i.used)]
        bill_id = []
        k = 1
        t.append(time.time())
        detail = {}
        while (c0 >= residual0) and (len(b0) > 0):
            # 先获得票据和金额的最大精确度
            # 每一轮筛选出可用的票据，0<x<=c
            # b1,c1是本轮循环中用到的票据和付款单金额
            t1 = time.time()
            memory_limit_0_digits, c1, residual1 = f_memory(len(b0), c0, residual0, log)  # todo 这步干嘛的
            for i in b0:
                i.memory_limit_amount = math.ceil(i.dislodge_0_amount / 10 ** memory_limit_0_digits)
            b1 = [i for i in b0 if (i.memory_limit_amount > 0) and (i.memory_limit_amount <= c1) and (not i.used)]
            # print(type(b1))
            constitue = []
            constitue = f_dp(b1, c1, constitue, residual1, best, log)

            bill_id += [i.id_ for i in constitue]
            real_best_amount = sum([i.dislodge_0_amount for i in constitue])
            # 更新b,c，计算剩余的c，保留小于剩余c的票据
            c0 = c0 - real_best_amount
            b0 = [i for i in b if (i.dislodge_0_amount > 0) and (i.dislodge_0_amount <= c0) and (not i.used)]
            t.append(time.time())
            detail[k] = {
                'id': [i.id_ for i in constitue],
                'used_amount': real_best_amount,
                'amount_gap': c0,
            }
            log.append({
                'round': k,
                'used_bill_num': len(constitue),
                'real_best_amount': real_best_amount,
                'remaining_free_bill_num': len(b0),
                'amount_gap': c0,
                'time': f'{t[-1] - t[-2]}second'})
            print(log[-1])
            k += 1
            t2 = time.time()
            print('---------------{}--------------------'.format(t2 - t1))
        real_total_best_amount = sum([i.amount for i in b if i.used])
        amount_gap = c - real_total_best_amount

        t2 = time.time()
        schemes = {
            'payment_order_id': payment_order_id,
            'payamount': c_original,
            'leftpayamount': amount_gap / 100,
            'billids': bill_id,
            'time': t2 - t1
        }
        if print_:
            a = [{'amount': bills.loc[i, 'amount'], 'id': i} for i in bill_id]
            log.append(a)
            print(log[-1])
        t.append(time.time())

        log.append({
            'used_total_bill_num': len(bill_id),
            'real_total_best_amount': real_total_best_amount / 100,
            'amount_gap': schemes['leftpayamount'],
            'total_time': f'{t[-1] - t[0]}second'})
        print(log[-1])

        return {'success': 1, 'schemes': schemes}, log
    except:
        log.append({'error': traceback.format_exc()})
        # print(log[-1])
        return {'success': 0, 'mesg': traceback.format_exc()}, log


# 批量配票
def pack_batch(bills, payment_order_list, reverse=True, sortmode=0, residual=10000):
    t1 = time.time()
    r_list = []
    w_list = []
    w_new = bills
    w_used_list = []
    log_list = []
    payment_order_list.sort(key=lambda x: x['amount'], reverse=reverse)
    for i in range(len(payment_order_list)):
        print(f'第{i}份付款单，共{len(payment_order_list)}份付款单')
        w_list.append(w_new)
        c = payment_order_list[i]
        w_temp = w_list[i]
        payment_order_id = c['id']
        c_temp = c['amount']
        r_temp, log_temp = pack(w_temp, c_temp, payment_order_id, sortmode, residual)

        if r_temp['success'] == 0:
            # print(log_temp)
            print(f'第{i}份付款单出错')
            break

        r_list.append(r_temp)

        log_list.append(log_temp)

        w_used_temp = r_temp['schemes']['billids']
        w_used_list.append(w_used_temp)
        w_new = [j for j in w_temp if j['id'] not in w_used_temp]

    result = {}
    l = len(r_list)
    if l == len(payment_order_list):
        result['success'] = 1
    else:
        result['success'] = 0
    result['completed_num'] = l
    result['schemes'] = []
    for r_temp in r_list:
        result['schemes'].append(r_temp['schemes'])
    t2 = time.time()
    result['total_time'] = t2 - t1
    return result, log_list




class IndexHandler(RequestHandler):
    def get(self):
        self.write('bill_AI测试')


# 单次配票
class bill_AI(RequestHandler):
    executor = ThreadPoolExecutor(1)

    @coroutine
    def post(self):
        ip = self.request.host
        path = self.request.uri
        data = json.loads(self.request.body)
        used_time = datetime.datetime.now()
        remote_ip = self.request.remote_ip
        l = yield self.dectation(ip, path, used_time, remote_ip, data)
        self.write(str(l).replace("'", '"'))

    @run_on_executor
    def dectation(self, ip, path, used_time, remote_ip, data):
        try:
            p, log = pack(
                w=list(data['bills']),
                c=data['payamount'],
                payment_order_id=data.get('payment_order_id', ''),
                sortmode=int(data.get('sortmode', 0)),
                residual=data.get('residual', 10000))
            response = str(p)
        except Exception as e:
            print(e)
            response = str({'success': 0})

        return response


# 批量配票
class bill_AI_batch(RequestHandler):
    executor = ThreadPoolExecutor(1)

    @coroutine
    def post(self):
        ip = self.request.host
        path = self.request.uri
        data = json.loads(self.request.body)
        used_time = datetime.datetime.now()
        remote_ip = self.request.remote_ip
        l = yield self.dectation(ip, path, used_time, remote_ip, data)
        self.write(str(l).replace("'", '"'))

    @run_on_executor
    def dectation(self, ip, path, used_time, remote_ip, data):
        try:
            p, log = pack_batch(
                bills=list(data['bills']),
                payment_order_list=data['payment_order_list'],
                reverse=data.get('reverse', True),
                sortmode=int(data.get('sortmode', 0)),
                residual=data.get('residual', 10000))
            response = str(p)
        except Exception as e:
            print(e)
            response = str({'success': 0, 'completed_num': 0})

        return response


app = Application([
    (r"/", IndexHandler),
    (r'/bill_AI', bill_AI),
    (r'/bill_AI_batch', bill_AI_batch),
])





if __name__ == '__main__':
    app.listen(8787)
    print('started')
    tornado.ioloop.IOLoop.instance().start()